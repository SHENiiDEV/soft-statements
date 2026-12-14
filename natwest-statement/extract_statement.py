import pymupdf, json, sys, os, re

def extract_statement_data(pdf_path):
    doc = pymupdf.open(pdf_path)
    p0 = doc[0]
    
    data = {
        "statement_info": {},
        "mandatory_transactions": [],
        "transactions": []
    }
    
    info = data["statement_info"]
    
    # 1. Header info from Page 0
    p0_spans = []
    for b in p0.get_text('dict')['blocks']:
        if 'lines' in b:
            for l in b['lines']:
                for s in l['spans']:
                    if s['text'].strip() and s['font'] != 'SF_':
                        p0_spans.append(s)
                        
    for s in p0_spans:
        x, y = s['origin']
        t = s['text'].strip()
        if 40 <= y <= 50:
            if 50 <= x <= 160: info['account_name'] = t
            elif 230 <= x <= 280: info['account_number'] = t
            elif 285 <= x <= 330: info['sort_code'] = t
            
    # Address
    address = []
    for s in p0_spans:
        x, y = s['origin']
        t = s['text'].strip()
        if 50 <= x <= 70 and 120 <= y <= 180:
            address.append(t)
    info['address_lines'] = address
    
    # Summary
    for s in p0_spans:
        x, y = s['origin']
        t = s['text'].strip()
        if x > 410 and 120 <= y <= 240:
            if 125 <= y <= 135: info['statement_date'] = t
            elif 140 <= y <= 150: info['period_covered'] = t
            elif 155 <= y <= 165:
                num = t.replace('£', '').replace(',', '').replace('OD', '').strip()
                info['previous_balance'] = float(num) if num else 0.0
                info['previous_balance_od'] = 'OD' in t
            elif 170 <= y <= 180:
                num = t.replace('£', '').replace(',', '').strip()
                info['paid_in'] = float(num) if num else 0.0
            elif 185 <= y <= 195:
                num = t.replace('£', '').replace(',', '').strip()
                info['withdrawn'] = float(num) if num else 0.0
            elif 200 <= y <= 210:
                num = t.replace('£', '').replace(',', '').replace('OD', '').strip()
                info['new_balance'] = float(num) if num else 0.0
                info['new_balance_od'] = 'OD' in t
            elif 212 <= y <= 222: info['bic'] = t
            elif 226 <= y <= 236: info['iban'] = t
            
    # Banner
    banner_texts = []
    for s in p0_spans:
        x, y = s['origin']
        t = s['text'].strip()
        if 260 <= y <= 305:
            banner_texts.append(t)
    if any('120,000' in bt for bt in banner_texts):
        info['banner_type'] = 'fscs_120k'
    elif any('Welcome' in bt for bt in banner_texts):
        info['banner_type'] = 'welcome'
    else:
        info['banner_type'] = 'custom'
        info['banner_lines'] = banner_texts

    # Footer version & legal
    last_page = doc[-1]
    for b in last_page.get_text('dict')['blocks']:
        if 'lines' in b:
            for l in b['lines']:
                for s in l['spans']:
                    t = s['text'].strip()
                    if 'RETSTMT' in t:
                        info['version_code'] = t
                    if 'National Westminster Bank Plc' in t:
                        info['legal_entity_prefix'] = t

    # Branch address from last page
    for b in last_page.get_text('dict')['blocks']:
        if 'lines' in b:
            for l in b['lines']:
                for s in l['spans']:
                    t = s['text'].strip()
                    if ('Morpeth' in t or 'Branch' in t) and s['origin'][1] < 400:
                        info['branch_address'] = t

    # Extract all transactions across pages
    all_transactions = []
    for pno in range(len(doc)):
        p = doc[pno]
        spans = []
        for b in p.get_text('dict')['blocks']:
            if 'lines' in b:
                for l in b['lines']:
                    for s in l['spans']:
                        if s['text'].strip() and s['font'] != 'SF_':
                            spans.append(s)

        # Check if Debit interest details is on this page
        debit_y = None
        for s in spans:
            if 'Debit interest details' in s['text']:
                debit_y = s['bbox'][1] - 5
                break
                
        # find horizontal grey lines
        lines_y = []
        for d in p.get_drawings():
            if d['color'] == (0.75, 0.75, 0.75) or d['color'] == [0.75, 0.75, 0.75]:
                for it in d.get('items', []):
                    if it[0] == 'l' and abs(it[1].y - it[2].y) < 0.1:
                        lines_y.append(round(it[1].y, 2))
        lines_y = sorted(list(set(lines_y)))
        if not ("Paid In(£)" in p.get_text() and "Withdrawn(£)" in p.get_text()) or not lines_y:
            continue
            
        y_min = 334.0 if pno == 0 else 87.0
        y_max = debit_y if debit_y is not None else 766.0
        table_lines = [y for y in lines_y if y_min <= y <= y_max]
        if len(table_lines) < 2:
            continue
            
        for i in range(len(table_lines) - 1):
            y_top = table_lines[i]
            y_bot = table_lines[i+1]
            if i == 0 and pno == 0:
                # header row
                continue
            if i == 0 and pno > 0:
                # header row on continuation page
                continue
                
            row_spans = [s for s in spans if y_top - 0.5 <= s['origin'][1] <= y_bot + 1.5]
            if not row_spans:
                continue
                
            # Check if this row is Brought forward
            row_text = " ".join(s['text'].strip() for s in row_spans)
            if 'BROUGHT FORWARD' in row_text:
                if pno == 0:
                    # initial row
                    pass
                else:
                    # continuation brought forward - skip so we don't duplicate
                    continue
                    
            date_str = ""
            desc_lines = []
            paid_in_str = None
            withdrawn_str = None
            balance_str = None
            is_od = False
            
            # Sort row spans by y, then x
            row_spans.sort(key=lambda s: (round(s['origin'][1], 1), s['origin'][0]))
            
            # Group description by y line
            y_groups = {}
            for s in row_spans:
                x, y = s['origin']
                t = s['text'].strip()
                if not t: continue
                if x < 100:
                    date_str = (date_str + " " + t).strip()
                elif 100 <= x < 355:
                    y_key = round(y, 1)
                    if y_key not in y_groups:
                        y_groups[y_key] = []
                    y_groups[y_key].append(t)
                elif 355 <= x < 400:
                    paid_in_str = t.replace(',', '').strip()
                elif 400 <= x < 465:
                    withdrawn_str = t.replace(',', '').strip()
                elif 465 <= x < 522:
                    balance_str = t.replace(',', '').strip()
                elif x >= 522:
                    if 'OD' in t:
                        is_od = True
                        
            desc_lines = [" ".join(y_groups[yk]) for yk in sorted(y_groups.keys())]
            description = "\n".join(desc_lines)
            
            if not description and not date_str and not balance_str:
                continue
                
            txn = {
                "date": date_str if date_str else None,
                "description": description,
                "paid_in": float(paid_in_str) if paid_in_str else None,
                "withdrawn": float(withdrawn_str) if withdrawn_str else None,
                "balance": float(balance_str) if balance_str else None,
                "is_od": is_od
            }
            if 'BROUGHT FORWARD' in description:
                txn["is_brought_forward"] = True
                
            all_transactions.append(txn)
            
    data["transactions"] = all_transactions
    return data

if __name__ == '__main__':
    pdf = sys.argv[1] if len(sys.argv) > 1 else 'samples/Statement_541045_26588889_20_Feb_2026.pdf'
    out = sys.argv[2] if len(sys.argv) > 2 else 'sample_feb_2026.json'
    d = extract_statement_data(pdf)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
    print(f"Extracted {len(d['transactions'])} transactions from {pdf} to {out}")
    print("Statement info:", json.dumps(d['statement_info'], indent=2))
