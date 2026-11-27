import requests
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.models import Category, Survey, Ticket, User
from app.services.assignment import asignar_ticket_automaticamente

router = APIRouter()
sesiones_whatsapp = {}


def enviar_mensaje_whatsapp(numero_destino, texto, mensaje_id_reply=None):
    token = settings.WHATSAPP_TOKEN
    phone_number_id = settings.WHATSAPP_PHONE_NUMBER_ID
    url = f"https://graph.facebook.com/v20.0/{phone_number_id}/messages"

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    data = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": numero_destino,
        "type": "text",
        "text": {"body": texto},
    }

    if mensaje_id_reply:
        data["context"] = {"message_id": mensaje_id_reply}

    try:
        requests.post(url, headers=headers, json=data)
    except Exception as e:
        print(f"❌ ERROR enviando WhatsApp: {e}", flush=True)


@router.get("/webhook")
async def verify_webhook(request: Request):
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")
    if mode == "subscribe" and token == settings.WHATSAPP_VERIFY_TOKEN:
        return Response(content=challenge, media_type="text/plain")
    return Response(content="Token inválido", status_code=403)