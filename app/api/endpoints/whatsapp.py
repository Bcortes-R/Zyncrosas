from fastapi import APIRouter, Request, Response, Depends
from sqlalchemy.orm import Session
import json
import requests
import os

from app.core.database import get_db
from app.models.models import Ticket, Tenant, User
from app.services.assignment import asignar_ticket_automaticamente
from app.api.dependencies import get_current_tenant

router = APIRouter()
VERIFY_TOKEN = "zyncro_lcb_2026"
sesiones_whatsapp = {}

def enviar_mensaje_whatsapp(numero_destino, texto):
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
    
    # FLUSH=TRUE obliga a Docker a imprimir esto de forma inmediata
    print(f"🚀 Intentando enviar respuesta a: {numero_destino}", flush=True)
    print(f"🔑 ID Teléfono usado: {phone_number_id}", flush=True)
    
    try:
        respuesta_meta = requests.post(url, headers=headers, json=data)
        print(f"🛑 RESPUESTA META: {respuesta_meta.status_code} - {respuesta_meta.text}", flush=True)
    except Exception as e:
        print(f"❌ ERROR CRÍTICO DE CONEXIÓN: {e}", flush=True)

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
    
    # DIAGNÓSTICO PROFUNDO: Ver exactamente qué envía Meta en vivo
    print(f"🤖 RAW WEBHOOK META: {json.dumps(body)}")

    try:
        entry = body.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})
        
        messages = value.get("messages", [])
        if messages:
            mensaje_info = messages[0]
            
            if mensaje_info.get("type") == "text":
                # EXTRACCIÓN SEGURA 100% A PRUEBA DE FALLOS
                numero_usuario = mensaje_info.get("from")
                
                # Si Meta usa el formato de ID encriptado (from_user_id), lo capturamos
                if not numero_usuario:
                    numero_usuario = mensaje_info.get("from_user_id")
                
                # Si definitivamente es un mensaje fantasma, lo abortamos
                if not numero_usuario:
                    return {"status": "ignored", "reason": "No sender ID found"}

                texto_recibido = mensaje_info.get("text", {}).get("body", "").lower().strip()
                estado_actual = sesiones_whatsapp.get(numero_usuario, "MENU_PRINCIPAL")
                tenant_id_real = current_tenant.id

                # --- LÓGICA DE MENÚ Y TICKETS ---
                if estado_actual == "MENU_PRINCIPAL":
                    if texto_recibido == "1":
                        respuesta = "🎓 *Soporte Phidias*\nPor favor envía tu código de estudiante o número de documento."
                        sesiones_whatsapp[numero_usuario] = "ESPERANDO_PHIDIAS"
                    elif texto_recibido == "2":
                        respuesta = "🌐 *Soporte de Red*\nIndícanos el número de salón para revisar el switch o el firewall."
                        sesiones_whatsapp[numero_usuario] = "ESPERANDO_RED"
                    elif texto_recibido == "3":
                        respuesta = "📅 *Reserva de Citas*\nPuedes ingresar directamente a nuestro portal: opreservas.liceodecolombia.edu.co\n(Escribe 'Hola' para volver al menú)"
                    elif texto_recibido == "4":
                        respuesta = "👨‍💻 *Soporte Técnico General*\nDescribe brevemente tu problema y un agente te contactará."
                        sesiones_whatsapp[numero_usuario] = "ESPERANDO_SOPORTE"
                    elif texto_recibido == "5":
                        respuesta = "🖥️ *Mantenimiento de Equipos*\nDescribe la falla física del equipo o hardware."
                        sesiones_whatsapp[numero_usuario] = "ESPERANDO_EQUIPOS"
                    elif texto_recibido == "6":
                        respuesta = "🔐 *Accesos y Correos*\nIndica el correo o usuario que requiere desbloqueo o cambio de clave."
                        sesiones_whatsapp[numero_usuario] = "ESPERANDO_CORREOS"
                    else:
                        respuesta = (
                            "¡Hola! Soy *Zyncro HelpDesk* 🦊, tu asistente virtual.\n\n"
                            "¿En qué te puedo ayudar hoy? Escribe el *número* de la opción deseada:\n\n"
                            "1️⃣ Problemas con la plataforma Phidias\n"
                            "2️⃣ Falla de internet o red en el salón\n"
                            "3️⃣ Sistema de reserva de citas\n"
                            "4️⃣ Hablar con soporte técnico general\n"
                            "5️⃣ Mantenimiento de Equipos y Hardware\n"
                            "6️⃣ Accesos, correos y desbloqueos"
                        )
                    enviar_mensaje_whatsapp(numero_usuario, respuesta)

                else:
                    categoria_id = None
                    titulo_ticket = ""

                    if estado_actual == "ESPERANDO_PHIDIAS":
                        titulo_ticket = "Soporte Phidias"
                        categoria_id = 1
                    elif estado_actual == "ESPERANDO_RED":
                        titulo_ticket = "Falla de Red/Internet"
                        categoria_id = 2
                    elif estado_actual == "ESPERANDO_SOPORTE":
                        titulo_ticket = "Soporte Técnico General"
                        categoria_id = 4
                    elif estado_actual == "ESPERANDO_EQUIPOS":
                        titulo_ticket = "Mantenimiento de Equipos"
                        categoria_id = 5
                    elif estado_actual == "ESPERANDO_CORREOS":
                        titulo_ticket = "Accesos y Correos"
                        categoria_id = 6

                    if categoria_id:
                        agente_asignado = asignar_ticket_automaticamente(db, tenant_id_real, categoria_id)
                        nuevo_ticket = Ticket(
                            tenant_id=tenant_id_real,
                            category_id=categoria_id,
                            assigned_agent_id=agente_asignado,
                            title=titulo_ticket,
                            description=texto_recibido,
                            contact_phone=numero_usuario,
                            status="open"
                        )
                        db.add(nuevo_ticket)
                        db.commit()
                        
                        mensaje_recepcion = f"✅ Hemos registrado tu reporte de {titulo_ticket}.\n\nEl ticket será gestionado en breve por un agente de Sistemas."
                        enviar_mensaje_whatsapp(numero_usuario, mensaje_recepcion)

                        if agente_asignado:
                            agente = db.query(User).filter(User.id == agente_asignado).first()
                            nombre_agente = agente.name if agente.name else agente.email.split('@')[0].capitalize()
                            mensaje_asignacion = f"👤 El ticket fue asignado a la persona {nombre_agente}."
                            enviar_mensaje_whatsapp(numero_usuario, mensaje_asignacion)
                        else:
                            enviar_mensaje_whatsapp(numero_usuario, "⏳ Tu ticket está en cola. Un agente será asignado pronto.")

                    sesiones_whatsapp[numero_usuario] = "MENU_PRINCIPAL"

            return {"status": "success", "message": "Procesado"}
        
        elif "statuses" in value:
            return {"status": "success", "message": "Ignorado pacificamente"}
            
        return {"status": "ignored"}

    except Exception as e:
        db.rollback()
        print(f"Error procesando el mensaje: {e}")
        return {"status": "error"}