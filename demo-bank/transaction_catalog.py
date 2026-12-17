"""Private, source-backed transaction catalog. No transactions or dates are invented."""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3

from native_banks import ROOT, NATIVE_BANKS, _sample_files

ISO=set('AL AD AT BY BE BA BG HR CY CZ DK EE FI FR DE GR HU IS IE IT LV LI LT LU MT MD MC ME NL MK NO PL PT RO RU SM RS SK SI ES SE CH TR UA GB US CA AU NZ JP CN HK SG IL AE GE AM AZ KZ TH IN BR MX ZA'.split())
MONEY=re.compile(r'^[+−-]?[£€$]?\s*[\d, ]+\.\d{2}(?:\s*(?:OD|DR|EUR|GBP|USD|RON))?$')
DATE_FORMATS=('%Y-%m-%d','%d.%m.%Y','%d/%m/%Y','%d %b %Y','%d %B %Y','%d %b %y','%d%b%Y','%d%b%y','%d/%m/%y')
CAT_WORDS={'Groceries':r'RIMI|TESCO|SAINSBURY|LIDL|ALDI|ASDA|MAXIMA|GROCER|PĀRTIK|PARTIK|MEGO|WAITROSE|CO.OP|SUPERMARKET',
           'Fuel':r'CIRCLE K|NESTE|VIADA|VIRŠI|VIRSI|PETROL|SHELL|FUEL',
           'Taxi':r'BOLT|UBER|YANDEX.TAXI|TAXI|TAKSI',
           'Transport':r'WWW.PV.LV|MOBILLY|TRANSPORT|RAIL|PARKING|CAURLA|PIETURAS|TRAIN',
           'Restaurant':r'RESTAUR|LIDO|MCDONALD|HESBURGER|KEBAB|PIZZA|WOLT|DELIVEROO|FOOD.BOLT',
           'Cafe':r'CAFE|COFFEE|KAFE|KAFIJ|COSTA|STARBUCK',
           'Pharmacy':r'APTIEKA|APOTHEKA|PHARMACY|CHEMIST',
           'Subscription':r'SPOTIFY|NETFLIX|GOOGLE|APPLE|BADOO|SUBSCRIPTION',
           'Telecom':r'TELECOM|TELE2|LMT|VODAFONE|BITE|INTERNET',
           'Utilities':r'UTILIT|ENERG|ELECTRIC|WATER|GAS BILL',
           'Shopping':r'STORE|SHOP|DROGAS|AMAZON|ALIEXPRESS|ZARA|H&M|PRIMARK'}
FINANCIAL=re.compile(r'REVOLUT|TRANSFERWISE|\bWISE\b|PAYSERA|SKRILL|NETELLER|TOP.?UP|TRUSTLY|CRYPTO|COINBASE|ATM|CASH WITHDRAW|SKAIDRAS NAUDAS|LOAN|INTEREST|NODOKL|DEBT|PARĀDA',re.I)
TRANSFER=re.compile(r'FASTER.?PAYMENT|\bFPO\b|\bTFR\b|\bTRANSFER\b|SENT MONEY|SENT TO|IZEJOŠAIS|\bSEPA\b',re.I)
CARD=re.compile(r'CARD|PURCHASE|PIRKUMS|\bPOS\b|\bDEB\b|\)\)\)|KORT|MCC|MAKSEKAART',re.I)
# Coordinates are used only for the installed statement layouts; unresolved PDFs are reported.
# amount bands = left, right, incoming(+1)/outgoing(-1)/signed(0).
LAYOUTS={
 'chase':(595,100,435,[(430,485,0)]),
 'citadele':(842,108,530,[(700,757,-1),(758,816,1)]),
 'halifax':(595,90,315,[(317,380,1),(389,458,-1)]),
 'hsbc':(595,90,345,[(345,389,-1),(430,474,1)]),
 'ing':(595,110,470,[(470,569,0)]),
 'lhv':(595,95,510,[(510,557,0)]),
 'lloyds':(595,90,315,[(317,380,1),(389,458,-1)]),
 'natwest':(595,108,350,[(350,397,1),(398,456,-1)]),
 'revolut':(595,122,330,[(330,402,-1),(410,487,1)]),
 'starling':(595,90,420,[(424,451,1),(464,508,-1)]),
 'swedbank':(595,109,425,[(430,485,0)]),
 'wise':(595,40,400,[(405,456,1),(458,509,-1)]),
}


def clean(value):
    if isinstance(value,list):value='\n'.join(str(v) for v in value)
    text=str(value or '').replace('\u00ad','-')
    text=re.sub(r'\b(?:REF|REFERENCE|AUTH)[ :#-]+[A-Z0-9-]+','',text,flags=re.I)
    text=re.sub(r'\b[A-Z]{2}\d{2}(?:\s+[A-Z0-9]{4}){2,7}(?:\s+[A-Z0-9]{1,4})?\b','',text)
    text=re.sub(r'\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b','',text)
    text=re.sub(r'\b\d{4,6}\*{3,}\d{4}\b|\b\d{12,19}\b|\b\d{6}[- ]\d{5}\b','',text)
    return ' '.join(text.split())[:1500]


def money(value):
    if value in (None,''):return Decimal('0')
    if isinstance(value,bool):raise ValueError('Boolean amount')
    s=str(value).replace('−','-').replace('\u00ad','-').replace(' ','').replace('\xa0','')
    for token in ('£','€','$','EUR','GBP','USD','RON','OD','DR'):s=s.replace(token,'')
    if ',' in s and '.' not in s and len(s.rsplit(',',1)[-1])==2:s=s.replace(',','.')
    else:s=s.replace(',','')
    v=Decimal(s)
    if not v.is_finite():raise ValueError('Non-finite amount')
    return v.quantize(Decimal('.01'))


def parse_date(value,year=None):
    if isinstance(value,list):value=next(iter(value),'')
    s=' '.join(str(value or '').replace('\u00a0',' ').replace(',','').split()).rstrip('.')
    s=re.sub(r'\bSept\b','Sep',s,flags=re.I)
    prefix=re.match(r'^(\d{1,2} [A-Za-z]+ \d{4})(?:\s|$)',s)
    if prefix:s=prefix[1]
    for fmt in DATE_FORMATS:
        try:return datetime.strptime(s,fmt).date().isoformat()
        except ValueError:pass
    if year:
        for fmt in ('%d %b','%d %B','%d%b','%d.%m','%d/%m'):
            try:return datetime.strptime(s+f' {year}',fmt+' %Y').date().isoformat()
            except ValueError:pass
    return None


def country_of(value):
    # Whitespace-delimited codes exclude domain endings such as .lv and bank IBANs.
    candidates=[]
    # A descriptor country occurs at the end, optionally followed by a terminal code.
    for code in re.findall(r'(?:^|\s)([A-Z]{2,3})(?=(?:\s+[A-Z0-9._/-]{2,24})?\s*$)',clean(value).upper()):
        code={'UK':'GB','GBR':'GB','LVA':'LV','EST':'EE','LTU':'LT','USA':'US'}.get(code,code)
        if code in ISO:candidates.append(code)
    return (candidates[-1],'descriptor_code') if candidates else (None,'unresolved')


def expense_category(text):
    # Match specific services before general brands (e.g. Uber Eats vs Uber).
    if re.search(r'\b(?:UBER[ *.-]*EATS|BOLT[ *.-]*FOOD|FOOD[ *.-]*BOLT|GREGGS)\b',text,re.I):
        return 'Restaurant'
    if re.search(r'\b(?:BOOTS UK|BOOTS PHARMACY)\b',text,re.I):
        return 'Pharmacy'
    if re.search(r'\b(?:NX BUS|TFL TRAVEL|LONDON UNDERGROUND)\b',text,re.I):
        return 'Transport'
    if re.search(r'\b(?:ONE STOP|LONDIS|MORRISONS|SELVER|PRISMA)\b',text,re.I):
        return 'Groceries'
    return category_of(text)


def category_of(text):
    for name,pattern in CAT_WORDS.items():
        if re.search(pattern,text,re.I):return name
    return 'Other'


def expense_reason(merchant,description,kind,amount):
    if amount>=0:return 'income_or_zero'
    if re.search(r'ĮEINANTIS|IENĀKOŠAIS|RECEIVED MONEY|SALARY|INCOMING PAYMENT',' '.join((description,kind)),re.I):return 'incoming_label'
    text=' '.join((merchant,description,kind))
    if re.search(r'OPENING|CLOSING|BROUGHT FORWARD|CARRIED FORWARD|BALANCE B/F|PRADINIS|SĀKUMA|BEIGU ATLIKUMS',text,re.I):return 'balance_row'
    if FINANCIAL.search(text):return 'financial_or_cash_movement'
    business=bool(re.match(r'^(?:SIA|UAB|OÜ|LIMITED|LTD)\b',merchant,re.I) or re.search(r'\b(?:LTD|LIMITED|PLC|GMBH)\b',merchant,re.I))
    if TRANSFER.search(text) and not business:return 'personal_or_unverified_transfer'
    if CARD.search(text) or business or category_of(text)!='Other' or re.search(r'DIRECT DEBIT',text,re.I):return None
    return 'unclassified_payment'


def normalize(bank,tx,currency,template_country,synthetic,year=None,last_date=None):
    def v(*keys):return next((tx[k] for k in keys if tx.get(k) not in (None,'')),None)
    merchant=v('merchant','party','sender_receiver_name','payer','counterparty','beneficiary_lines','description','desc','desc_lines') or ''
    details=v('details','description_lines','details_lines','purpose','sublines','sub_items') or ''
    kind=clean(v('type','transaction_type') or '')
    pair={'citadele':(('credit','kred'),('debit','deb')),'halifax':(('money_in',),('money_out',)),
          'hsbc':(('paid_in',),('paid_out',)),'lloyds':(('money_in',),('money_out',)),
          'natwest':(('paid_in',),('withdrawn',)),'revolut':(('money_in',),('money_out',)),
          'starling':(('amount_in',),('amount_out',)),'wise':(('incoming',),('outgoing',))}.get(bank)
    if pair and any(tx.get(k) not in (None,'') for keys in pair for k in keys):
        signed=abs(money(v(*pair[0])))-abs(money(v(*pair[1])))
    else:signed=money(v('amount'))
    source_date=v('date','posting_date') or (tx.get('sub_items') or [''])[0]
    if isinstance(source_date,list):source_date=next(iter(source_date),'')
    date=parse_date(source_date,year) or (last_date if not source_date else None)
    if bank=='wise':
        def without_metadata(value):
            parts=value if isinstance(value,list) else str(value or '').splitlines()
            return [p for p in parts if not re.search(r'Card ending|Transaction:|Reference:|\bTRANSFER-\d',str(p),re.I)]
        merchant=without_metadata(merchant);details=without_metadata(details)
    original_merchant=clean(merchant)
    detail_text=clean(details)
    raw_text=original_merchant if detail_text==original_merchant else ' '.join((original_merchant,detail_text)).strip()
    raw_parts=merchant if isinstance(merchant,list) else str(merchant).splitlines()
    parts=[clean(p) for p in raw_parts if clean(p)]
    if not parts:parts=['']
    merchant=parts[0]
    if re.fullmatch(r'PIRKUMS|PURCHASE|CARD PAYMENT|DEB|\)\)\)',merchant,re.I) and len(parts)>1:merchant=parts[1]
    # Remove card metadata lines before choosing a display name for PDF rows.
    if tx.get('_pdf'):
        choices=[p for p in parts if not parse_date(p,year) and not re.search(r'MCC|REF:|\*{3,}|^\d{2}/\d{2}/\d{4}',p,re.I)
                 and not re.fullmatch(r'PIRKUMS|PURCHASE|CARD PAYMENT|DEB|\)\)\)|Payment',p,re.I)]
        businesses=[p for p in choices if re.match(r'^(?:SIA|UAB|OÜ|LTD)\s+["\w]',p)]
        merchant=next((p for p in choices if category_of(p)!='Other'),businesses[0] if businesses else choices[0] if choices else '')
    country,evidence=country_of(merchant)
    if country is None:country,evidence=country_of(original_merchant)
    if country is None:country,evidence=country_of(details)
    explicit=tx.get('merchant_country') or tx.get('merchant_country_code')
    if isinstance(explicit,str) and explicit.upper() in ISO:country,evidence=explicit.upper(),'source_field'
    if synthetic and country is None:country,evidence=template_country,'synthetic_fixture'
    exclusion=expense_reason(merchant,raw_text,kind,signed)
    return dict(date=date,source_date=clean(source_date),merchant=merchant[:250],description=raw_text,
                amount=f'{signed:.2f}',currency=currency,merchant_country=country,country_evidence=evidence,
                category=tx.get('category') if tx.get('category') in CAT_WORDS else expense_category(raw_text),
                exclusion=exclusion,kind=kind,template_country=template_country)


def json_rows(bank,raw):
    if isinstance(raw,list):
        rows=[{**tx,'date':(tx.get('sub_items') or [''])[0]} for page in raw for tx in page if isinstance(tx,dict)]
        meta={}
    else:rows=raw.get('transactions',[]);meta={k:v for k,v in raw.items() if k!='transactions'}
    currency=raw.get('currency') if isinstance(raw,dict) else None
    if isinstance(currency,dict):currency=currency.get('code')
    if not currency:
        for parent in ('metadata','account_info','account_details'):
            obj=meta.get(parent,{})
            currency=obj.get('currency') or obj.get('valuta')
            if currency:break
    if currency not in {'GBP','EUR','USD','RON','CHF','PLN','SEK','DKK','NOK','CZK'}:
        currency=next(b['default_currency'] for b in NATIVE_BANKS if b['id']==bank)
    years=re.findall(r'(?<!\d)(?:19|20)\d{2}(?!\d)',json.dumps(meta,ensure_ascii=False))
    return rows,currency,int(years[0]) if years else None


def pdf_rows(bank,path,template_country):
    import pymupdf
    doc=pymupdf.open(path)
    result=[]
    all_text='\n'.join(page.get_text() for page in doc)
    currency=next(b['default_currency'] for b in NATIVE_BANKS if b['id']==bank)
    codes=re.findall(r'\b(?:EUR|GBP|USD|RON|CHF|PLN|SEK|DKK|NOK|CZK)\b',all_text[:2500])
    if codes:currency=codes[0]
    elif '£' in all_text:currency='GBP'
    elif '€' in all_text:currency='EUR'
    year_match=re.search(r'(?<!\d)((?:19|20)\d{2})(?!\d)',all_text[:2200])
    year=int(year_match.group(1)) if year_match else None
    config=LAYOUTS[bank]
    if bank=='citadele' and template_country=='LV' and doc[0].rect.height>doc[0].rect.width:config=(612,113,349,[(518,564,0)])
    last_date=None
    def page_data(page):
        scale=page.rect.width/config[0]
        start,end=config[1]*scale,config[2]*scale
        spans=[];lines=[];amount_lines=[]
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                text=' '.join(''.join(s['text'] for s in line['spans']).replace('\u00ad','-').split())
                lines.append((line['bbox'],text))
                amount_lines.append(line['spans'])
                for s in line['spans']:spans.append((s['bbox'],s['text']))
        headers=[box[3] for box,text in lines if box[3]-box[1]>3 and re.sub(r'[^a-z]','',text.lower()) in {'date','data','datums','dataprocesarii'}]
        top=max(headers) if headers else 25
        candidates=[]
        for line_spans in amount_lines:
            for low,high,sign in config[3]:
                pieces=[s for s in line_spans if low*scale<=s['bbox'][2]<=high*scale and s['bbox'][0]>=low*scale-12]
                if not pieces:continue
                # Type3 PDFs may draw a minus sign and digits using different fonts.
                compact=''.join(s['text'] for s in sorted(pieces,key=lambda s:s['bbox'][0]))
                compact=' '.join(compact.replace('\u00ad','-').split()).rstrip('.')
                y=min(s['bbox'][1] for s in pieces)
                if y<top or y>page.rect.height-38 or not MONEY.fullmatch(compact):continue
                if pieces:
                    val=money(compact)
                    if sign:val=abs(val)*sign
                    candidates.append((y,val))
        grouped=[]
        for y,value in sorted(candidates):
            if grouped and abs(grouped[-1][0]-y)<4:grouped[-1][1]+=value
            else:grouped.append([y,value])
        rules=[];segments={}
        for d in page.get_drawings():
            r=d['rect']
            if r.height<1 and r.width>20:
                segments[round(r.y0,1)]=segments.get(round(r.y0,1),0)+r.width
            if r.width>page.rect.width*.6 and r.height<200:
                rules.extend([r.y0,r.y1])
        rules.extend(y for y,width in segments.items() if width>page.rect.width*.6)
        rules=sorted(set(round(v,2) for v in rules))
        return lines,top,grouped,rules,start,end
    cached={}
    def get_page(index):
        if index not in cached:cached[index]=page_data(doc[index])
        return cached[index]
    for page_index,page in enumerate(doc):
        lines,top,grouped,rules,start,end=get_page(page_index)
        for n,(y,value) in enumerate(grouped):
            upper=max(y-5,max((r for r in rules if top<r<y),default=y-5))
            next_money=grouped[n+1][0]-3 if n+1<len(grouped) else page.rect.height-40
            if bank=='hsbc':
                markers=[box[1] for box,text in lines if 90*page.rect.width/595<=box[0]<139*page.rect.width/595
                         and re.fullmatch(r'\)\)\)|DD|BP|CR|SO|VIS|TFR|DR|CIR|CHQ',text.strip())]
                marker=max((v for v in markers if v<=y+1),default=y-5)
                if y-marker<120:upper=marker-2
            next_date=min((box[1]-3 for box,text in lines if box[0]<start and box[1]>y+5 and parse_date(text,year)),default=next_money)
            lower=min(next_money,next_date,min((r for r in rules if r>y+3),default=next_money))
            if bank=='hsbc':lower=min(lower,min((v-2 for v in markers if v>y+1),default=lower))
            body=[(b[1],b[0],text) for b,text in lines if start<=b[0]<end and b[1]>=upper-1 and b[1]<lower-1]
            body=[text for _,_,text in sorted(body)]
            if n==len(grouped)-1 and page_index+1<len(doc):
                next_lines,next_top,next_groups,_,next_start,next_end=get_page(page_index+1)
                leading_end=next_groups[0][0]-3 if next_groups else next_top
                body.extend(text for box,text in sorted(next_lines,key=lambda item:(item[0][1],item[0][0]))
                            if next_start<=box[0]<next_end and next_top<box[1]<leading_end)
            dates=[text for box,text in lines if box[0]<start and upper-1<=box[1]<lower-1 and parse_date(text,year)]
            if bank=='wise':dates=[text for text in body if parse_date(text,year)]
            source_date=dates[0] if dates else ''
            if source_date:last_date=source_date
            if not body:continue
            result.append(dict(date=source_date or last_date,amount=str(value),merchant=body,
                               details='\n'.join(body),type='\n'.join(body[:2]),_pdf=True))
    doc.close()
    return result,currency,year


SCHEMA='''
CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY,bank_id TEXT,name TEXT,kind TEXT,origin TEXT,country TEXT,status TEXT,rows INTEGER,included INTEGER,reason TEXT);
CREATE TABLE IF NOT EXISTS operations(id TEXT PRIMARY KEY,bank_id TEXT,source_id TEXT,position INTEGER,date TEXT,source_date TEXT,merchant TEXT,description TEXT,amount TEXT,currency TEXT,merchant_country TEXT,country_evidence TEXT,category TEXT,kind TEXT,template_country TEXT,synthetic INTEGER);
CREATE TABLE IF NOT EXISTS country_overrides(operation_id TEXT PRIMARY KEY,country TEXT,updated_at TEXT);
CREATE INDEX IF NOT EXISTS operations_filter ON operations(bank_id,merchant_country,currency);
CREATE INDEX IF NOT EXISTS operations_template ON operations(bank_id,template_country,currency);
CREATE VIEW IF NOT EXISTS catalog_examples AS
WITH numbered AS (
 SELECT o.*,ROW_NUMBER() OVER (
  PARTITION BY source_id,bank_id,template_country,date,merchant,description,amount,currency,synthetic
  ORDER BY position,id) occurrence FROM operations o
), ranked AS (
 SELECT numbered.*,ROW_NUMBER() OVER (
  PARTITION BY bank_id,template_country,date,merchant,description,amount,currency,synthetic,occurrence
  ORDER BY source_id,position,id) example_rank,
 COUNT(*) OVER (
  PARTITION BY bank_id,template_country,date,merchant,description,amount,currency,synthetic,occurrence
 ) repeated_sources FROM numbered
)
SELECT * FROM ranked WHERE example_rank=1;
'''


def catalog_path():
    explicit=os.environ.get('TRANSACTION_CATALOG_DB')
    return Path(explicit) if explicit else Path(os.environ.get('STATEMENTS_DB') or ROOT/'demo-bank/data/statements.sqlite3').with_name('transaction_catalog.sqlite3')


@contextmanager
def connect(path=None):
    path=Path(path or catalog_path());path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=30);db.row_factory=sqlite3.Row
    db.executescript(SCHEMA);db.execute('PRAGMA journal_mode=WAL')
    try:path.chmod(0o600)
    except PermissionError:pass
    try:
        with db:yield db
    finally:db.close()


def source_key(bank,fingerprint):return hashlib.sha256((bank+fingerprint).encode()).hexdigest()[:24]


def build_catalog(path=None):
    source_records=[];ops=[];seen_docs={};seen_data={};bank_stats={}
    for bank in NATIVE_BANKS:
        stats=Counter();bank_id=bank['id']
        files=list(_sample_files(bank_id))
        # Structured sources first; PDF counterparts remain in the audit inventory.
        files.sort(key=lambda pair:(pair[0]['kind']!='json',pair[0]['name'].startswith('public/'),pair[0]['name']))
        structured_signatures=set()
        for item,source in files:
            stats['files']+=1
            try:fingerprint=hashlib.sha256(source.read_bytes()).hexdigest()
            except OSError:
                source_records.append(dict(id=hashlib.sha256((bank_id+item['name']).encode()).hexdigest()[:24],bank_id=bank_id,name=item['name'],kind=item['kind'],origin='report',country=item['country'],status='review',rows=0,included=0,reason='Source could not be read'))
                stats['review_files']+=1;continue
            sid=source_key(bank_id,fingerprint)
            # Keep source filenames even for identical copies, but never duplicate their operations.
            audit_id=hashlib.sha256((bank_id+item['name']).encode()).hexdigest()[:24]
            synthetic=item['name'].startswith('public/')
            record=dict(id=audit_id,bank_id=bank_id,name=item['name'],kind=item['kind'],origin='synthetic' if synthetic else 'report',country=item['country'],status='parsed',rows=0,included=0,reason='')
            if sid in seen_docs:
                record.update(status='duplicate',reason='Identical file already indexed');source_records.append(record);stats['duplicate_files']+=1;continue
            seen_docs[sid]=True
            try:
                if item['kind']=='json':
                    rows,currency,year=json_rows(bank_id,json.loads(source.read_text()))
                else:
                    # Text is always read to check availability, including paired PDFs.
                    import pymupdf
                    with pymupdf.open(source) as pdf:has_text=any(p.get_text().strip() for p in pdf)
                    if not has_text:record.update(status='review',reason='No text layer; OCR required');source_records.append(record);stats['review_files']+=1;continue
                    rows,currency,year=pdf_rows(bank_id,source,item['country'])
                record['rows']=len(rows);stats['source_rows']+=len(rows)
                normalized=[];last_date=None
                exclusions=Counter()
                for position,row in enumerate(rows):
                    if not isinstance(row,dict):continue
                    try:
                        op=normalize(bank_id,row,currency,item['country'],synthetic,year,last_date)
                        last_date=op['date'] or last_date
                        if op['exclusion']:exclusions[op['exclusion']]+=1;continue
                        if not op['merchant']:exclusions['empty_merchant']+=1;continue
                        if not op['date']:exclusions['unresolved_date']+=1;continue
                        normalized.append((position,op))
                    except (ValueError,TypeError,InvalidOperation):exclusions['invalid_row']+=1
                signatures={(op['template_country'],op['date'],op['merchant'].casefold(),op['amount'],op['currency']) for _,op in normalized}
                if item['kind']=='pdf' and signatures and signatures<=structured_signatures:
                    record.update(status='paired_json',reason='All purchase signatures match indexed JSON; use structured source')
                    source_records.append(record);stats['paired_pdf']+=1;continue
                if item['kind']=='json':structured_signatures.update(signatures)
                digest=hashlib.sha256(json.dumps([op for _,op in normalized],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                if normalized and (bank_id,digest) in seen_data:
                    record.update(status='duplicate_data',reason='Same operation sequence already indexed');stats['duplicate_files']+=1
                else:
                    seen_data[(bank_id,digest)]=True
                    for position,op in normalized:
                        oid=hashlib.sha256(f'{sid}:{position}'.encode()).hexdigest()[:32]
                        op.pop('exclusion')
                        ops.append(dict(id=oid,bank_id=bank_id,source_id=audit_id,position=position,synthetic=int(synthetic),**op))
                    record['included']=len(normalized);record['reason']=json.dumps(exclusions,ensure_ascii=False)
                    stats['included']+=len(normalized);stats.update(exclusions)
                    if not rows:record.update(status='review',reason='No transaction rows recognised');stats['review_files']+=1
                source_records.append(record)
            except Exception as error:
                record.update(status='review',reason=f'{type(error).__name__}: source could not be parsed')
                source_records.append(record);stats['review_files']+=1
        bank_stats[bank_id]=dict(stats)
    with connect(path) as db:
        current_ids={r['id'] for r in source_records}
        retained=[dict(r) for r in db.execute('SELECT * FROM sources') if r['id'] not in current_ids]
        for source in retained:
            source['status']='snapshot'
            source['reason']='Imported catalog snapshot; original file is not on this server.'
        retained_ids={r['id'] for r in retained}
        retained_ops=[dict(r) for r in db.execute('SELECT * FROM operations') if r['source_id'] in retained_ids]
        # A server may have only the imported snapshot, with no private files to reparse.
        for op in retained_ops:
            if op['category'] == category_of(op['description']):
                op['category'] = expense_category(op['description'])
        source_records.extend(retained);ops.extend(retained_ops)
        db.execute('DELETE FROM operations');db.execute('DELETE FROM sources')
        for table,records in [('sources',source_records),('operations',ops)]:
            if records:
                keys=list(records[0]);sql=f'INSERT INTO {table} ({",".join(keys)}) VALUES ({",".join("?" for _ in keys)})'
                db.executemany(sql,[[r[k] for k in keys] for r in records])
    return dict(files=len(source_records),operations=len(ops),banks=bank_stats)


def query_catalog(bank,country,currency=None,search='',unknown=False,synthetic=False,limit=100,offset=0,path=None,basis='template'):
    conditions=['o.bank_id=?'];args=[bank]
    if unknown:conditions.append('COALESCE(c.country,o.merchant_country) IS NULL')
    else:conditions.append('o.template_country=?' if basis=='template' else 'COALESCE(c.country,o.merchant_country)=?');args.append(country)
    if not synthetic:conditions.append('o.synthetic=0')
    if currency:conditions.append('o.currency=?');args.append(currency)
    if search:conditions.append('(o.merchant LIKE ? OR o.description LIKE ?)');args.extend(['%'+search+'%']*2)
    where=' AND '.join(conditions)
    with connect(path) as db:
        total=db.execute(f'SELECT COUNT(*) FROM catalog_examples o LEFT JOIN country_overrides c ON c.operation_id=o.id WHERE {where}',args).fetchone()[0]
        rows=db.execute(f'''SELECT o.*,s.name source_name,s.kind source_kind,COALESCE(c.country,o.merchant_country) country,
                    CASE WHEN c.country IS NOT NULL THEN 'manual' ELSE o.country_evidence END evidence
                    FROM catalog_examples o JOIN sources s ON s.id=o.source_id LEFT JOIN country_overrides c ON c.operation_id=o.id
                    WHERE {where} ORDER BY o.date DESC,o.merchant,o.id LIMIT ? OFFSET ?''',args+[min(max(limit,1),200),max(offset,0)]).fetchall()
        unknown_count=db.execute('SELECT COUNT(*) FROM catalog_examples o LEFT JOIN country_overrides c ON c.operation_id=o.id WHERE o.bank_id=? AND COALESCE(c.country,o.merchant_country) IS NULL AND o.synthetic=0',(bank,)).fetchone()[0]
        demo_only = not total and not synthetic and db.execute(
            'SELECT MIN(synthetic) FROM operations WHERE bank_id=? AND template_country=?',
            (bank,country)).fetchone()[0] == 1
    return dict(total=total,unknown=unknown_count,items=[dict(r) for r in rows],demo_only=demo_only)


def unresolved_merchants(bank,search='',limit=50,offset=0,path=None):
    with connect(path) as db:
        where='o.bank_id=? AND o.synthetic=0 AND o.merchant_country IS NULL AND c.country IS NULL AND o.merchant LIKE ?'
        args=[bank,'%'+search+'%']
        total=db.execute(f'SELECT COUNT(DISTINCT o.merchant) FROM operations o LEFT JOIN country_overrides c ON c.operation_id=o.id WHERE {where}',args).fetchone()[0]
        rows=db.execute(f'''SELECT o.*,s.name source_name,COUNT(*) group_count,MIN(o.date) first_date,MAX(o.date) last_date,
                        COUNT(DISTINCT o.source_id) source_count
                        FROM operations o JOIN sources s ON s.id=o.source_id LEFT JOIN country_overrides c ON c.operation_id=o.id
                        WHERE {where} GROUP BY o.merchant ORDER BY group_count DESC,o.merchant LIMIT ? OFFSET ?''',args+[min(max(limit,1),200),max(offset,0)]).fetchall()
        count=db.execute(f'SELECT COUNT(*) FROM operations o LEFT JOIN country_overrides c ON c.operation_id=o.id WHERE {where}',args).fetchone()[0]
    items=[]
    for row in rows:
        item=dict(row);item['id']='merchant-'+hashlib.sha256(item['merchant'].encode()).hexdigest()[:20];items.append(item)
    return dict(total=total,unknown=count,items=items,grouped=True)


def confirm_merchants(bank,merchants,country,path=None):
    if not merchants or len(merchants)>200 or not all(isinstance(m,str) for m in merchants):raise ValueError('Выберите продавцов.')
    with connect(path) as db:
        rows=db.execute(f'''SELECT o.id FROM operations o LEFT JOIN country_overrides c ON c.operation_id=o.id
                            WHERE o.bank_id=? AND o.merchant_country IS NULL AND c.country IS NULL
                            AND o.merchant IN ({','.join('?' for _ in merchants)})''',[bank]+merchants).fetchall()
    ids=[r[0] for r in rows]
    if not ids:raise ValueError('Операции уже проверены. Обновите список.')
    # Apply in one transaction after the user explicitly confirms a descriptor group.
    if country not in ISO:raise ValueError('Неизвестная страна.')
    with connect(path) as db:
        db.executemany('INSERT INTO country_overrides VALUES (?,?,?) ON CONFLICT(operation_id) DO NOTHING',[(oid,country,datetime.now().isoformat()) for oid in ids])
    return len(ids)


def confirm_country(bank,ids,country,path=None):
    if country not in ISO or not ids or len(ids)>200:raise ValueError('Select up to 200 operations and a country')
    with connect(path) as db:
        for oid in ids:
            row=db.execute('SELECT merchant_country FROM operations WHERE id=? AND bank_id=?',(oid,bank)).fetchone()
            if not row or row[0] is not None:raise ValueError('Only unresolved operations of this bank can be confirmed')
        db.executemany('INSERT INTO country_overrides VALUES (?,?,?) ON CONFLICT(operation_id) DO UPDATE SET country=excluded.country,updated_at=excluded.updated_at',[(oid,country,datetime.now().isoformat()) for oid in ids])


def audit_catalog(path=None):
    with connect(path) as db:
        return [dict(row) for row in db.execute('SELECT * FROM sources ORDER BY bank_id,name')]
