"""Portrait Citadele Latvia test layout. The test footer cannot be disabled by JSON."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import math
import pymupdf

from logo import draw_citadele_logo

WIDTH, HEIGHT = 612, 792
LEFT, RIGHT = 49.88, 562.88
FIRST_ROW, NEXT_ROW, BOTTOM = 243.05, 28.5, 744
SIZE, LEADING, PADDING = 7.5, 10.688, 4.8
BLACK, MUTED, RULE = (0.12,)*3, (0.38,)*3, (0.84,)*3


def amount(value):
    if isinstance(value,bool):raise ValueError('Amount must be numeric')
    value=Decimal(str(value or '0').replace('−','-').replace(' ','').replace('\xa0','').replace(',',''))
    if not value.is_finite():raise ValueError('Amount must be finite')
    return value.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)


def signed(value):
    return f'{value:+,.2f}'.replace('-','−')


def lines(value):
    if isinstance(value,list):return [str(v) for v in value]
    return str(value or '').splitlines()


def wrap(value,font,width):
    result=[]
    for source in lines(value):
        current=''
        for word in source.split():
            trial=(current+' '+word).strip()
            if font.text_length(trial,SIZE)<=width:
                current=trial
                continue
            if current:result.append(current);current=''
            for char in word:
                if current and font.text_length(current+char,SIZE)>width:
                    result.append(current);current=''
                current+=char
        if current:result.append(current)
    return result


def generate_latvian(data,font_regular_path,font_bold_path):
    if not str(data.get('doc_nr') or data.get('id_code') or '').strip():
        raise ValueError('Personal/registration code is required')
    txs=data.get('transactions',[])
    if not isinstance(txs,list) or len(txs)>2000 or not all(isinstance(t,dict) for t in txs):
        raise ValueError('A list of up to 2000 transactions is required')
    font=pymupdf.Font(fontfile=font_regular_path)
    bold=pymupdf.Font(fontfile=font_bold_path)
    currency=str(data.get('currency') or 'EUR')
    metadata=[data.get('account_holder'),
              f"Personas kods / Reģ. Nr.: {data.get('doc_nr') or data.get('id_code')}",
              data.get('address'),f"Konta numurs (IBAN): {data.get('iban','')}",
              f"Konta veids: {data.get('account_type') or 'C smart'}",f'Valūta: {currency}']
    metadata_lines=[];meta_y=115.5
    for value in metadata:
        wrapped=wrap(str(value or '').replace('\n',', '),font,513) or ['']
        metadata_lines.extend((line,meta_y+n*9) for n,line in enumerate(wrapped))
        meta_y+=max(15.5,len(wrapped)*9+2)
    header_shift=max(0,meta_y+4.89-213.39)
    first_row=FIRST_ROW+header_shift
    if first_row>BOTTOM-30:raise ValueError('Account details are too long for the first page')
    opening=amount(data.get('opening_balance'))
    credit_total=debit_total=Decimal('0')
    prepared=[]
    for tx in txs:
        credit=amount(tx.get('credit') or tx.get('kred'))
        debit=amount(tx.get('debit') or tx.get('deb'))
        if 'amount' in tx and not credit and not debit:
            movement=amount(tx['amount']);credit=max(movement,Decimal('0'));debit=max(-movement,Decimal('0'))
        if credit<0 or debit<0:raise ValueError('Credit/debit must be non-negative')
        credit_total+=credit;debit_total+=debit
        details=[]
        for value in (tx.get('type'),tx.get('details') or tx.get('purpose'),tx.get('payer') or tx.get('counterparty')):
            details.extend(wrap(value,font,231))
        movement=[]
        if debit:movement.append(signed(-debit))
        if credit:movement.append(signed(credit))
        if not movement:movement=['0.00']
        columns=[wrap(tx.get('date'),font,53),details,
                 wrap(tx.get('pay_no') or tx.get('payment_no'),font,81),
                 wrap(tx.get('ref') or tx.get('bank_ref'),font,73),movement]
        prepared.append(columns)

    # Row fragments preserve long descriptions across page boundaries, with no truncation.
    plans=[[]];y=first_row
    for columns in prepared:
        total=max(1,max(map(len,columns)));cursor=0
        while cursor<total:
            capacity=math.floor((BOTTOM-y-PADDING)/LEADING)
            if capacity<1:plans.append([]);y=NEXT_ROW;continue
            count=min(total-cursor,capacity)
            height=count*LEADING+PADDING
            plans[-1].append((y,height,[c[cursor:cursor+count] for c in columns],cursor+count==total))
            cursor+=count;y+=height

    # Summary, explanatory text and issuer block move together to a new page if needed.
    summary_height=150
    if y+summary_height>BOTTOM:plans.append([]);y=NEXT_ROW
    summary_y=y+11
    doc=pymupdf.open()
    stamp=pymupdf.open();stamp_page=stamp.new_page(width=842,height=595)
    draw_citadele_logo(stamp_page)
    logo_rect=pymupdf.Rect()
    for drawing in stamp_page.get_drawings():logo_rect|=drawing['rect']
    timestamp=str(data.get('timestamp') or data.get('generated_at') or datetime.now().strftime('%d.%m.%Y %H:%M'))

    def text(page,x,y,value,size=SIZE,is_bold=False,right=False,color=BLACK):
        value=str(value or '')
        selected=bold if is_bold else font
        if right:x-=selected.text_length(value,size)
        page.insert_text(pymupdf.Point(x,y),value,fontname='LV_BOLD' if is_bold else 'LV_REG',fontsize=size,color=color)

    def rule(page,y):
        page.draw_line(pymupdf.Point(LEFT,y),pymupdf.Point(RIGHT,y),color=RULE,width=.35)

    for index,rows in enumerate(plans):
        page=doc.new_page(width=WIDTH,height=HEIGHT)
        page.insert_font(fontname='LV_REG',fontfile=font_regular_path)
        page.insert_font(fontname='LV_BOLD',fontfile=font_bold_path)
        text(page,24,22,timestamp,7)
        heading='Citadele internetbanka'
        text(page,(WIDTH-font.text_length(heading,7))/2,22,heading,7)
        if index==0:
            page.show_pdf_page(pymupdf.Rect(49.88,39.38,108.7,68.52),stamp,0,clip=logo_rect)
            text(page,LEFT,90.49,'Konta pārskats',8,is_bold=True)
            for line,yy in metadata_lines:text(page,LEFT,yy,line,7.5,color=MUTED)
            text(page,52.55,213.39+header_shift,f"No {data.get('date_from','')} līdz {data.get('date_to','')}",7.5,is_bold=True)
            text(page,515.72,213.39+header_shift,'Sākuma atlikums:',7.5,is_bold=True,right=True)
            text(page,560.2,213.39+header_shift,signed(opening),7.5,is_bold=True,right=True)
            rule(page,217.93+header_shift)
            text(page,52.55,232.63+header_shift,'Datums',7.5,is_bold=True)
            text(page,113.61,227.29+header_shift,'Veids',7.5,is_bold=True)
            text(page,113.61,237.98+header_shift,'Darījuma detaļas',7.5,is_bold=True)
            text(page,351.31,232.63+header_shift,'Maks. Nr.',7.5,is_bold=True)
            text(page,440.07,232.63+header_shift,'Trans. Nr.',7.5,is_bold=True)
            text(page,560.2,227.29+header_shift,'Debets',7.5,is_bold=True,right=True)
            text(page,560.2,237.98+header_shift,'Kredīts',7.5,is_bold=True,right=True)
            rule(page,first_row)
        for top,height,columns,completed in rows:
            for column,x in enumerate((55.18,116.28,353.98,442.74,557.52)):
                for line_number,value in enumerate(columns[column]):
                    size=SIZE
                    if column==4:
                        size=min(SIZE,39/max(1,font.text_length(value,SIZE))*SIZE)
                    text(page,x,top+10.2+line_number*LEADING,value,size,right=column==4)
            if completed:rule(page,top+height)
        if index==len(plans)-1:
            close=opening+credit_total-debit_total
            for n,(label,value) in enumerate([('Debeta apgrozījums:',-debit_total),('Kredīta apgrozījums:',credit_total),('Beigu atlikums:',close)]):
                yy=summary_y+n*17
                text(page,512,yy,label,7.5,is_bold=n==2,right=True)
                text(page,557.52,yy,signed(value),7.5,is_bold=n==2,right=True)
                rule(page,yy+6)
            yy=summary_y+53
            note='Šis ir testēšanai paredzēts konta pārskata paraugs. Tas nav bankas izsniegts dokuments.'
            for line in wrap(note,font,430):
                text(page,55.18,yy,line,7.5);yy+=LEADING
            rule(page,yy+2)
            yy+=22
            text(page,LEFT,yy,'Citadele Latvija · testēšanas paraugs',6)
            text(page,LEFT,yy+11,timestamp,6)
        # Explicit test mark remains clear on every page, separate from the page counter.
        text(page,RIGHT,777,'ТЕСТОВЫЙ ОБРАЗЕЦ',9,is_bold=True,right=True,color=(.7,0,.12))
        text(page,24,777,'https://online.citadele.lv',7)
        text(page,588,777,f'{index+1}/{len(plans)}',7,right=True)
    stamp.close()
    return doc
