"""One successful ledger entry per clearly marked non-financial demo PDF."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
from notification_rules import inr,ist_time,provider_label

INK=colors.HexColor("#163f36")
MUTED=colors.HexColor("#527167")
LINE=colors.HexColor("#d9e7df")
LIGHT=colors.HexColor("#edf5eb")
WHITE=colors.white
AMBER=colors.HexColor("#f8efd8")
FONT="Helvetica";BOLD="Helvetica-Bold"

def render_receipt(data):
    output=BytesIO()
    document=SimpleDocTemplate(output,pagesize=A4,leftMargin=42,rightMargin=42,
        topMargin=42,bottomMargin=56,title="MetroFlex - Demo fare receipt",author="MetroFlex student prototype")
    base=ParagraphStyle("base",fontName=FONT,fontSize=10,leading=14,textColor=INK,spaceAfter=0)
    muted=ParagraphStyle("muted",parent=base,fontSize=9,leading=13,textColor=MUTED)
    label=ParagraphStyle("label",parent=muted,fontName=BOLD,fontSize=9)
    heading=ParagraphStyle("heading",parent=base,fontName=BOLD,fontSize=23,leading=29)
    white=ParagraphStyle("white",parent=base,textColor=WHITE)
    amount=ParagraphStyle("amount",parent=white,fontName=BOLD,fontSize=28,leading=33)
    small=ParagraphStyle("small",parent=muted,fontSize=8,leading=11)
    width=A4[0]-84
    def p(value,style=base):return Paragraph(escape(str(value if value is not None else "Not recorded")),style)
    def two_column(rows):
        table=Table([[p(k,label),p(v)] for k,v in rows],colWidths=[135,width-135],hAlign="LEFT")
        table.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),10),
            ("BOTTOMPADDING",(0,0),(-1,-1),10),("LEFTPADDING",(0,0),(-1,-1),12),
            ("RIGHTPADDING",(0,0),(-1,-1),12),("LINEBELOW",(0,0),(-1,-1),.5,LINE)]))
        return table
    booking=data["kind"]=="booking"
    provider=provider_label(data["provider"])
    story=[p("METROFLEX / PASSENGER PORTAL",label),Spacer(1,10),
           p("Demo fare receipt",heading),Spacer(1,6),
           p("Booking fare" if booking else "Additional destination fare",muted),Spacer(1,18)]
    warning=Table([[p("DEMONSTRATION ONLY - NOT A REAL PAYMENT RECEIPT",label)]],colWidths=[width])
    warning.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),AMBER),("TOPPADDING",(0,0),(-1,-1),11),("BOTTOMPADDING",(0,0),(-1,-1),11),("LEFTPADDING",(0,0),(-1,-1),12)]))
    story.extend([warning,Spacer(1,18)])
    card=Table([[p("RECORDED DEMO AMOUNT",white)],[p(inr(data["amount_paise"]),amount)],[p(provider+" | Successful fare ledger entry",white)]],colWidths=[width])
    card.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),INK),("LEFTPADDING",(0,0),(-1,-1),16),("RIGHTPADDING",(0,0),(-1,-1),16),("TOPPADDING",(0,0),(-1,0),15),("BOTTOMPADDING",(0,-1),(-1,-1),15)]))
    story.extend([card,Spacer(1,17)])
    rows=[
        ("Receipt / payment reference",data["id"]),("Ticket reference",data["ticket_id"]),
        ("Recorded (IST)",ist_time(data["recorded_at"])),("Fare type","Digital fare" if data["fare_type"]=="discounted" else "Standard fare"),
        ("Boarding station",data["source"]),
    ]
    if booking:rows.append(("Original booked destination",data["destination"]))
    elif data["route_snapshot_available"]:
        rows.extend([("Previous destination",data["previous_destination"]),("Revised destination",data["destination"])])
    else:rows.append(("Destination at payment","Historical modification link unavailable"))
    rows.append(("Ticket version at event",data["ticket_version"]))
    story.extend([two_column(rows),Spacer(1,17),
                  p("This document reports one committed MetroFlex demonstration fare payment. It is not an account statement, tax invoice, official CMRL receipt or valid transit ticket. The amount is not evidence of real money charged.",small),
                  Spacer(1,8),p("Booking and additional-fare ledger amounts are shown individually. This receipt does not issue a refund, modify a ticket or record a new payment.",small)])
    def footer(canvas,doc):
        canvas.setStrokeColor(LINE);canvas.line(42,42,A4[0]-42,42)
        canvas.setFillColor(MUTED);canvas.setFont(FONT,8)
        canvas.drawString(42,28,"MetroFlex | Independent student demonstration")
        canvas.drawRightString(A4[0]-42,28,str(doc.page))
    document.build(story,onFirstPage=footer,onLaterPages=footer)
    return output.getvalue()
