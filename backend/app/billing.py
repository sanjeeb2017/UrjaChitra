"""Customer-supplied billing contact details and source-backed monthly PDFs."""
import calendar
from datetime import datetime
import hashlib
from html import escape
from io import BytesIO
import json
import math
import os
from pathlib import Path
import tempfile
from threading import RLock
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[2]
_lock=RLock()

def contact_path(user_id):
    configured=Path(os.getenv('BILLING_DETAILS_DIRECTORY','customer_details'))
    root=(configured if configured.is_absolute() else ROOT/configured).resolve()
    key=hashlib.sha256((os.getenv('DATA_MODE','demo')+':'+user_id).encode()).hexdigest()
    path=(root/(key+'.json')).resolve()
    if not path.is_relative_to(root):raise ValueError('Invalid customer details path')
    return path

def get_contact(user_id,default_name):
    path=contact_path(user_id)
    if not path.exists():return {'name':default_name,'address':''}
    with _lock:return json.loads(path.read_text(encoding='utf-8'))

def save_contact(user_id,name,address,**extra):
    path=contact_path(user_id)
    details={**{k:v for k,v in extra.items() if k in ('email','phone')},'name':name,'address':address,'updated_at':datetime.now(ZoneInfo('Asia/Kolkata')).isoformat()}
    with _lock:
        path.parent.mkdir(parents=True,exist_ok=True)
        temporary=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,suffix='.tmp',delete=False) as f:
                temporary=Path(f.name);json.dump(details,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
            os.replace(temporary,path)
        finally:
            if temporary and temporary.exists():temporary.unlink()
    return details

def period_label(value):
    value=str(value)
    return calendar.month_name[int(value[4:6])]+' '+value[:4]

def formatted(value,decimals=2):
    if value is None:return 'Not available'
    try:
        number=float(value)
        return f'{number:,.{decimals}f}' if math.isfinite(number) else 'Not available'
    except (TypeError,ValueError):return 'Not available'

def bill_pdf(profile,bill,contact,history):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image,KeepTogether
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import reportlab
    with _lock:
        if 'UrjaStatement' not in pdfmetrics.getRegisteredFontNames():
            candidates=[os.getenv('BILL_FONT_PATH',''), 'C:/Windows/Fonts/arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',str(Path(reportlab.__file__).parent/'fonts'/'Vera.ttf')]
            font=next(Path(p) for p in candidates if p and Path(p).is_file())
            pdfmetrics.registerFont(TTFont('UrjaStatement',str(font)))
    ink=colors.HexColor('#193948');teal=colors.HexColor('#188777');muted=colors.HexColor('#607581');line=colors.HexColor('#dce7e8')
    base=ParagraphStyle('Base',fontName='UrjaStatement',fontSize=9,leading=14,textColor=ink,alignment=TA_LEFT)
    small=ParagraphStyle('Small',parent=base,fontSize=8,leading=12,textColor=muted)
    title=ParagraphStyle('Title',parent=base,fontSize=22,leading=28,textColor=ink)
    section=ParagraphStyle('Section',parent=base,fontSize=12,leading=17,textColor=teal,spaceAfter=9)
    amount=ParagraphStyle('Amount',parent=base,fontSize=21,leading=29,textColor=teal)
    def p(value,style=base):return Paragraph(escape(str(value if value is not None and value!='' else 'Not available')).replace('\n','<br/>'),style)
    output=BytesIO()
    document=SimpleDocTemplate(output,pagesize=A4,rightMargin=42,leftMargin=42,topMargin=32,bottomMargin=45,title='UrjaChitra - '+period_label(bill['posting_month']),author='UrjaChitra')
    width=A4[0]-84
    logo=ROOT/'frontend'/'public'/'Urjachitra-transparent.png'
    brand=Image(str(logo),width=83,height=73) if logo.exists() else p('UrjaChitra',section)
    heading=Table([[brand,[p('Monthly bill summary',title),p(period_label(bill['posting_month']),section),p('Generated from available utility billing records',small)]]],colWidths=[105,width-105])
    heading.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),0),('BOTTOMPADDING',(0,0),(-1,-1),15),('LINEBELOW',(0,0),(-1,-1),1,line)]))
    story=[heading,Spacer(1,20)]
    name=contact.get('name') or 'Customer name unavailable'
    address=contact.get('address') or 'Address not provided'
    service=' / '.join(str(profile[k]) for k in ('division','section') if profile.get(k)) or 'Not available'
    identity=Table([[[p('CUSTOMER',small),p(name,section),p(address)],
                    [p('ACCOUNT DETAILS',small),p('Account: '+str(profile['contract_account_code'])),p('Meter: '+str(profile['meter_code'])),p('Service area: '+service),p('Postal details are supplied by the customer.',small)]]],colWidths=[width*.51,width*.49])
    identity.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(0,0),0),('RIGHTPADDING',(0,0),(0,0),18)]))
    story.extend([identity,Spacer(1,20)])
    totals=Table([[[p('NET BILLED AMOUNT',small),p(('INR '+formatted(bill.get('net_billed_amount'))) if bill.get('net_billed_amount') is not None else 'Not available',amount)],
                   [p('BILLED ENERGY',small),p(formatted(bill.get('net_units_kwh'))+' kWh' if bill.get('net_units_kwh') is not None else 'Not available',amount)]]],colWidths=[width*.51,width*.49])
    totals.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#edf6f2')),('BOX',(0,0),(-1,-1),.6,line),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),14),('TOPPADDING',(0,0),(-1,-1),12),('BOTTOMPADDING',(0,0),(-1,-1),12)]))
    story.extend([totals,Spacer(1,22),p('Bill and usage details',section)])
    details=[('Posting month',period_label(bill['posting_month'])),('Tariff / rate category',bill.get('rate_category') or profile.get('tariff_category')),('Billing unit',bill.get('billing_uom')),('Supply type',bill.get('supply_type')),('Sanctioned load (kW)',formatted(bill.get('san_load_kw'))),('Billed apparent energy (kVAh)',formatted(bill.get('net_units_kvah')))]
    table=Table([[p(label,small),p(value)] for label,value in details],colWidths=[width*.45,width*.55])
    table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,-1),.3,line)]))
    story.extend([table,Spacer(1,20)])
    story.extend([p('About this statement',section),p('This is a generated billing summary, not the original utility invoice. Posting month is not an exact consumption-cycle date. Missing or withheld values are shown as unavailable, not zero. Invoice number, payment status, due date, tax breakdown and charge components were not supplied by the utility data.',small)])
    generated=datetime.now(ZoneInfo('Asia/Kolkata')).strftime('%d %b %Y, %H:%M IST')
    def footer(canvas,doc):
        canvas.setFont('UrjaStatement',8);canvas.setFillColor(muted)
        canvas.drawString(42,25,'UrjaChitra | Generated '+generated)
        canvas.drawRightString(A4[0]-42,25,'Page '+str(doc.page))
    document.build(story,onFirstPage=footer,onLaterPages=footer)
    return output.getvalue()
