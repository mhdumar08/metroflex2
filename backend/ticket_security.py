"""Signed, versioned QR tokens for MetroFlex's own virtual AFC system."""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import jwt
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))
SECRET_NAME = "METROFLEX_TICKET_SECRET"
PREFIX = "METROFLEX-DEMO:"
ISSUER = "metroflex-prototype"
AUDIENCE = "metroflex-virtual-afc"
TICKET_LIFETIME_HOURS = 24

def ticket_secret():
    secret = os.environ.get(SECRET_NAME, "")
    if len(secret) < 43 or secret == os.environ.get("METROFLEX_JWT_SECRET"):
        raise RuntimeError("Configure a separate ticket signing secret using configure_ticketing.py")
    return secret

def expiry_from(issued_at):
    return issued_at + timedelta(hours=TICKET_LIFETIME_HOURS)

def make_ticket_payload(ticket_id, version, issued_at, expires_at):
    if str(UUID(ticket_id)) != ticket_id or type(version) is not int or version < 1:
        raise ValueError("Invalid ticket identity")
    claims = {
        "sub": ticket_id, "ver": version, "iss": ISSUER, "aud": AUDIENCE,
        "iat": issued_at, "exp": expires_at, "purpose": "demo-ticket",
    }
    return PREFIX + jwt.encode(claims, ticket_secret(), algorithm="HS256")

def decode_ticket_payload(payload):
    if not isinstance(payload, str) or not payload.startswith(PREFIX):
        raise jwt.InvalidTokenError("Not a MetroFlex demo ticket")
    claims = jwt.decode(
        payload[len(PREFIX):], ticket_secret(), algorithms=["HS256"],
        issuer=ISSUER, audience=AUDIENCE,
        options={"require": ["sub", "ver", "iss", "aud", "iat", "exp", "purpose"]},
    )
    try:
        valid_id = str(UUID(claims["sub"])) == claims["sub"]
    except (ValueError, TypeError, AttributeError):
        valid_id = False
    if (not valid_id or type(claims["ver"]) is not int or claims["ver"] < 1
            or claims["purpose"] != "demo-ticket"):
        raise jwt.InvalidTokenError("Invalid MetroFlex demo ticket claims")
    return claims["sub"], claims["ver"]

def render_demo_qr(payload):
    """Render an original, visibly labelled demo QR in SVG."""
    from reportlab.graphics.shapes import Drawing, Rect, String
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics import renderSVG
    from reportlab.lib import colors

    drawing = Drawing(300, 350)
    drawing.add(Rect(0, 0, 300, 350, fillColor=colors.white, strokeColor=None))
    drawing.add(String(150, 330, "METROFLEX", fontName="Helvetica-Bold",
                       fontSize=15, textAnchor="middle", fillColor=colors.black))
    qr = QrCodeWidget(payload, barWidth=260, barHeight=260, barBorder=4,
                      x=20, y=45)
    drawing.add(qr)
    drawing.add(String(150, 22, "DEMO ONLY - NOT A VALID CMRL TICKET",
                       fontName="Helvetica-Bold", fontSize=10,
                       textAnchor="middle", fillColor=colors.black))
    return renderSVG.drawToString(drawing)
