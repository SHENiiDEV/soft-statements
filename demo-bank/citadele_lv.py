"""Latvian-language test template. Every page is permanently marked as a test sample."""
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

FONT_ROOT = Path(__file__).resolve().parent.parent/'citadele-statement/assets/fonts'


def render_to_file(data, output_path):
    if not str(data.get('doc_nr') or '').strip():
        raise ValueError('Personal/registration code is required for this test template')
    for name,file in [('CitadeleLV','arial.ttf'),('CitadeleLVBold','arialbd.ttf')]:
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name,str(FONT_ROOT/file)))
    normal=ParagraphStyle('normal',fontName='CitadeleLV',fontSize=8,leading=10)
    bold=ParagraphStyle('bold',parent=normal,fontName='CitadeleLVBold')
    right=ParagraphStyle('right',parent=normal,alignment=TA_RIGHT)
    def p(value,style=normal):
        return Paragraph(escape(str(value or '')).replace('\n','<br/>'),style)
    def money(value):
        result=Decimal(str(value or '0').replace(' ',''))
        if not result.is_finite():raise ValueError('Invalid amount')
        return result.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    def page(canvas,doc):
        canvas.saveState()
        canvas.setFont('CitadeleLVBold',9)
        canvas.setFillColor(colors.HexColor('#b80030'))
        canvas.drawString(50,letter[1]-30,'TESTA PARAUGS / ТЕСТОВЫЙ ОБРАЗЕЦ')
        canvas.setFont('CitadeleLV',7)
        canvas.drawString(50,24,'Tikai testēšanai. Nav bankas izsniegts dokuments.')
        canvas.drawRightString(letter[0]-50,24,f'Lapa {doc.page}')
        canvas.translate(letter[0]/2,letter[1]/2)
        canvas.rotate(35)
        canvas.setFillColor(colors.Color(.7,.1,.2,alpha=.16))
        canvas.setFont('CitadeleLVBold',34)
        canvas.drawCentredString(0,0,'TESTA PARAUGS')
        canvas.restoreState()
    currency=data.get('currency','EUR')
    opening=money(data.get('opening_balance'))
    paid_in=paid_out=Decimal('0')
    story=[p('Citadele Latvija · TESTA PARAUGS',bold),Spacer(1,14),p('Konta pārskats',bold),Spacer(1,10)]
    for line in [data.get('account_holder'),f"Personas kods / Reģ. Nr.: {data.get('doc_nr','')}",data.get('address'),
                 f"Konta numurs (IBAN): {data.get('iban','')}",f"Konta veids: {data.get('account_type') or 'C smart'}",f'Valūta: {currency}']:
        story.append(p(line))
    story.extend([Spacer(1,12),p(f"No {data.get('date_from','')} līdz {data.get('date_to','')}",bold),
                  p(f'Sākuma atlikums: {opening:.2f} {currency}',bold),Spacer(1,7)])
    rows=[[p('Datums',bold),p('Veids / Darījuma detaļas',bold),p('Maks. Nr.',bold),p('Trans. Nr.',bold),p('Debets / Kredīts',bold)]]
    for tx in data.get('transactions',[]):
        credit,debit=money(tx.get('credit')),money(tx.get('debit'))
        if credit<0 or debit<0:raise ValueError('Credit/debit must be positive')
        paid_in+=credit;paid_out+=debit
        details='\n'.join(str(tx.get(key) or '') for key in ('type','counterparty','details'))
        amount=credit-debit
        rows.append([p(tx.get('date')),p(details),p(tx.get('payment_no')),p(tx.get('bank_ref')),p(f'{amount:+.2f}',right)])
    table=Table(rows,colWidths=[57,242,51,70,92],repeatRows=1,hAlign='LEFT')
    table.setStyle(TableStyle([
        ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),3),('RIGHTPADDING',(0,0),(-1,-1),3),
        ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),
        ('LINEABOVE',(0,0),(-1,0),.5,colors.lightgrey),
        ('LINEBELOW',(0,0),(-1,-1),.3,colors.lightgrey)]))
    story.extend([table,Spacer(1,12)])
    for label,value in [('Debeta apgrozījums',paid_out),('Kredīta apgrozījums',paid_in),('Beigu atlikums',opening+paid_in-paid_out)]:
        story.append(p(f'{label}: {value:.2f} {currency}',bold))
    SimpleDocTemplate(str(output_path),pagesize=letter,leftMargin=50,rightMargin=50,topMargin=49,bottomMargin=45).build(story,onFirstPage=page,onLaterPages=page)
