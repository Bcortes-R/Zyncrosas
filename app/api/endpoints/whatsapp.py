from fastapi import APIRouter, Request, Response, Depends
from sqlalchemy.orm import Session
import json
import requests
import os

from app.core.database import get_db
from app.models.models import Ticket, Tenant, User, BotMenu, Survey
from app.services.assignment import asignar_ticket_automaticamente
from app.api.dependencies import get_current_tenant

router = APIRouter()
VERIFY_TOKEN = "zyncro_lcb_2026"
# Diccionario en memoria para rastrear el flujo de conversación
sesiones_whatsapp = {}

def enviar_mensaje_whatsapp(numero_destino, texto, mensaje_id_reply=None):
    token = os.getenv("WHATSAPP_TOKEN")
    phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
    url = f"https://graph.facebook.com/v20.0/{phone_number_id}/messages"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    data = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": numero_destino,
        "type": "text",
        "text": {"body": texto}
    }
    
    # LA LLAVE MAESTRA: Vincular la respuesta al mensaje original del usuario
    if mensaje_id_reply:
        data["context"] = {"message_id": mensaje_id_reply}
        
    print(f"🚀 Enviando a {numero_destino}", flush=True)
    try:
        respuesta_meta = requests.post(url, headers=headers, json=data)
        print(f"🛑 META HTTP {respuesta_meta.status_code}: {respuesta_meta.text}", flush=True)
    except Exception as e:
        print(f"❌ ERROR: {e}", flush=True)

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
    print(f"🤖 RAW WEBHOOK META: {json.dumps(body)}")

    try:
        entry = body.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})
        
        messages = value.get("messages", [])
        if messages:
            mensaje_info = messages[0]
            
            if mensaje_info.get("type") == "text":
                id_mensaje_entrante = mensaje_info.get("id")
                
                contactos = value.get("contacts", [{}])
                wa_id = contactos[0].get("wa_id")
                numero_usuario = wa_id or mensaje_info.get("from")
                
                if not numero_usuario:
                    numero_usuario = mensaje_info.get("from_user_id")
                
                if not numero_usuario:
                    return {"status": "ignored", "reason": "No sender ID found"}

                texto_recibido = mensaje_info.get("text", {}).get("body", "").lower().strip()
                estado_actual = sesiones_whatsapp.get(numero_usuario, "MENU_PRINCIPAL")
                tenant_id_real = current_tenant.id

                # --- 1. MODO ENCUESTA (CSAT) ---
                if estado_actual.startswith("ENCUESTA_TICKET_"):
                    ticket_id = int(estado_actual.split("_")[2])
                    
                    if texto_recibido in ["1", "2", "3", "4", "5"]:
                        nueva_encuesta = Survey(
                            ticket_id=ticket_id,
                            rating=int(texto_recibido)
                        )
                        db.add(nueva_encuesta)
                        db.commit()
                        enviar_mensaje_whatsapp(numero_usuario, "¡Gracias por tus comentarios! Nos ayuda a mejorar el servicio. 🦊", id_mensaje_entrante)
                        sesiones_whatsapp[numero_usuario] = "MENU_PRINCIPAL"
                    else:
                        enviar_mensaje_whatsapp(numero_usuario, "Por favor, responde únicamente con un número del 1 al 5. ⭐️", id_mensaje_entrante)
                    
                    return {"status": "success", "message": "Encuesta guardada"}


                # --- 2. MENU PRINCIPAL DINÁMICO (BOT MENU) ---
                if estado_actual == "MENU_PRINCIPAL":
                    
                    # A. Intentamos buscar si la opción coincide con el menú de la base de datos
                    opcion_db = db.query(BotMenu).filter(
                        BotMenu.tenant_id == tenant_id_real, 
                        BotMenu.option_number == texto_recibido
                    ).first()
                    
                    # B. Si el usuario ingresó una opción válida del menú dinámico
                    if opcion_db:
                        respuesta = f"{opcion_db.response_text}\n\n*Por favor, describe brevemente tu problema.*"
                        # Cambiamos el estado para saber que en el próximo mensaje crearemos el ticket
                        sesiones_whatsapp[numero_usuario] = f"ESPERANDO_TICKET_{opcion_db.category_id}"
                        enviar_mensaje_whatsapp(numero_usuario, respuesta, id_mensaje_entrante)
                    
                    # C. Si no es una opción válida, le mandamos el menú completo
                    else:
                        opciones_disponibles = db.query(BotMenu).filter(BotMenu.tenant_id == tenant_id_real).all()
                        
                        texto_menu = "¡Hola! Soy *Zyncro HelpDesk* 🦊, tu asistente virtual.\n\n¿En qué te puedo ayudar hoy? Escribe el *número* de la opción deseada:\n\n"
                        
                        # Armar menú de forma automática basado en las categorías registradas
                        if opciones_disponibles:
                            for op in opciones_disponibles:
                                texto_menu += f"{op.option_number}️⃣ {op.option_title}\n"
                        else:
                            # Menú por defecto (fallback) en caso de que no hayan configurado ninguno web
                            texto_menu += "1️⃣ Soporte General\n"
                            
                        enviar_mensaje_whatsapp(numero_usuario, texto_menu, id_mensaje_entrante)


                # --- 3. CREACIÓN Y DISPATCH DE TICKET ---
                elif estado_actual.startswith("ESPERANDO_TICKET_"):
                    # Extraer el ID de la categoría que seleccionó previamente
                    categoria_id = int(estado_actual.split("_")[2])
                    
                    # Buscar el nombre de la categoría para el título
                    categoria_obj = db.query(Category).filter(Category.id == categoria_id).first()
                    titulo_ticket = categoria_obj.name if categoria_obj else "Soporte General"

                    # ¡EL DISPATCHER EN ACCIÓN! Llama al algoritmo de assignment.py
                    agente_asignado = asignar_ticket_automaticamente(db, tenant_id_real, categoria_id)
                    
                    # Guarda el ticket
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
                    db.refresh(nuevo_ticket)
                    
                    mensaje_recepcion = f"✅ Hemos registrado tu reporte de *{titulo_ticket}* (Ticket #{nuevo_ticket.id}).\n\nEl ticket será gestionado en breve."
                    enviar_mensaje_whatsapp(numero_usuario, mensaje_recepcion, id_mensaje_entrante)

                    # Si el Dispatcher encontró un técnico desocupado, avisarle al usuario
                    if agente_asignado:
                        agente = db.query(User).filter(User.id == agente_asignado).first()
                        nombre_agente = agente.name if agente.name else agente.email.split('@')[0].capitalize()
                        mensaje_asignacion = f"👤 Tu ticket ha sido asignado a nuestro agente *{nombre_agente}* y se encuentra en revisión."
                        enviar_mensaje_whatsapp(numero_usuario, mensaje_asignacion, id_mensaje_entrante)
                    else:
                        enviar_mensaje_whatsapp(numero_usuario, "⏳ Todos nuestros agentes están ocupados. Tu ticket está en cola con prioridad.", id_mensaje_entrante)

                    # Reiniciar sesión
                    sesiones_whatsapp[numero_usuario] = "MENU_PRINCIPAL"

            return {"status": "success", "message": "Procesado"}
        
        elif "statuses" in value:
            return {"status": "success", "message": "Ignorado pacificamente"}
            
        return {"status": "ignored"}

    except Exception as e:
        db.rollback()
        print(f"Error procesando el mensaje: {e}", flush=True)
        return {"status": "error"}