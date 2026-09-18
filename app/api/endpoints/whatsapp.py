from fastapi import APIRouter, Request, Response, Depends
from sqlalchemy.orm import Session
import json
import requests

from app.core.database import get_db
from app.models.models import Ticket, Tenant
from app.services.assignment import asignar_ticket_automaticamente
from app.api.dependencies import get_current_tenant

router = APIRouter()

VERIFY_TOKEN = "zyncro_lcb_2026"

# Diccionario en memoria para manejar las sesiones
sesiones_whatsapp = {}

def enviar_mensaje_whatsapp(numero_destino, texto):
    # Tus credenciales exactas (ID del colegio y Token del curl)
    token = os.getenv("WHATSAPP_TOKEN")
    phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
    url = f"https://graph.facebook.com/v20.0/{phone_number_id}/messages"

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    data = {
        "messaging_product": "whatsapp",
        "to": numero_destino,
        "type": "text",
        "text": {"body": texto}
    }
    
    # Micrófono para capturar la respuesta de Meta
    respuesta_meta = requests.post(url, headers=headers, json=data)
    print(f"Respuesta secreta de Meta: {respuesta_meta.text}")

@router.get("/webhook")
async def verify_webhook(request: Request):
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        return Response(content=challenge, media_type="text/plain")
    return Response(content="Token inválido", status_code=403)

@router.post("/webhook")
async def receive_message(
    request: Request,
    db: Session = Depends(get_db),
    current_tenant: Tenant = Depends(get_current_tenant)
):
    body = await request.json()

    try:
        entry = body.get("entry", [])[0]
        changes = entry.get("changes", [])[0]
        value = changes.get("value", {})
        messages = value.get("messages", [])

        if messages:
            mensaje_info = messages[0]
            if mensaje_info.get("type") == "text":
                numero_usuario = mensaje_info["from"]
                texto_recibido = mensaje_info["text"]["body"].lower().strip()

                estado_actual = sesiones_whatsapp.get(numero_usuario, "MENU_PRINCIPAL")
                tenant_id_real = current_tenant.id

                respuesta = ""

                # --- ESTADO 1: MENÚ PRINCIPAL ---
                if estado_actual == "MENU_PRINCIPAL":
                    if texto_recibido == "1":
                        respuesta = "🎓 *Soporte Phidias*\nPor favor envía tu código de estudiante o número de documento."
                        sesiones_whatsapp[numero_usuario] = "ESPERANDO_PHIDIAS"

                    elif texto_recibido == "2":
                        respuesta = "🌐 *Soporte de Red*\nIndícanos el número de salón para revisar el switch o el firewall."
                        sesiones_whatsapp[numero_usuario] = "ESPERANDO_RED"

                    elif texto_recibido == "3":
                        respuesta = "📅 *Reserva de Citas*\nPuedes ingresar directamente a nuestro portal: opreservas.liceodecolombia.edu.co\n(Escribe 'Hola' para volver al menú)"
                        # Aquí no hay ticket, solo información

                    elif texto_recibido == "4":
                        respuesta = "👨‍💻 *Soporte Técnico*\nDescribe brevemente tu problema y un agente te contactará."
                        sesiones_whatsapp[numero_usuario] = "ESPERANDO_SOPORTE"

                    else:
                        respuesta = (
                            "¡Hola! Soy *Zyncro HelpDesk* 🦊, tu asistente virtual.\n\n"
                            "¿En qué te puedo ayudar hoy? Escribe el *número* de la opción deseada:\n\n"
                            "1️⃣ Problemas con la plataforma Phidias\n"
                            "2️⃣ Falla de internet o red en el salón\n"
                            "3️⃣ Sistema de reserva de citas\n"
                            "4️⃣ Hablar con soporte técnico"
                        )

                # --- ESTADO 2: RECIBIENDO DATOS Y CREANDO TICKETS ---
                else:
                    categoria_id = None
                    titulo_ticket = ""

                    if estado_actual == "ESPERANDO_PHIDIAS":
                        titulo_ticket = "Soporte Phidias"
                        categoria_id = 1
                        respuesta = f"✅ ¡Listo! Hemos registrado el código '{texto_recibido}'. El equipo de sistemas lo revisará pronto."

                    elif estado_actual == "ESPERANDO_RED":
                        titulo_ticket = "Falla de Red/Internet"
                        categoria_id = 2
                        respuesta = f"✅ Entendido. Hemos reportado la falla en el salón '{texto_recibido}'. Un técnico revisará la infraestructura."

                    elif estado_actual == "ESPERANDO_SOPORTE":
                        titulo_ticket = "Soporte Técnico General"
                        categoria_id = 4
                        respuesta = "✅ Tu reporte ha sido enviado con éxito. Te contactaremos a la brevedad."

                    # Inyectamos el ticket en la BD
                    if categoria_id:
                        agente_asignado = asignar_ticket_automaticamente(db, tenant_id_real, categoria_id)

                        nuevo_ticket = Ticket(
                            tenant_id=tenant_id_real,
                            category_id=categoria_id,
                            assigned_agent_id=agente_asignado,
                            title=titulo_ticket,
                            description=texto_recibido,
                            status="open"
                        )
                        db.add(nuevo_ticket)
                        db.commit()
                        print(f"¡Ticket creado! Detalles: {titulo_ticket} - {texto_recibido}")

                    # Limpiamos la memoria
                    sesiones_whatsapp[numero_usuario] = "MENU_PRINCIPAL"

                enviar_mensaje_whatsapp(numero_usuario, respuesta)

    except Exception as e:
        db.rollback()
        print(f"Error procesando el mensaje: {e}")
