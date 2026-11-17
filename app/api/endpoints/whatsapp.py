from fastapi import APIRouter, Request, Response, Depends
from sqlalchemy.orm import Session
import json
import requests
import os

from app.core.database import get_db
from app.models.models import Ticket, Tenant, User, Survey, Category
from app.services.assignment import asignar_ticket_automaticamente

# NOTA: Quitamos get_current_tenant porque Meta no envía tokens de inicio de sesión.
router = APIRouter()
VERIFY_TOKEN = "zyncro_lcb_2026"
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
    if mode == "subscribe" and token == VERIFY_TOKEN:
        return Response(content=challenge, media_type="text/plain")
    return Response(content="Token inválido", status_code=403)

@router.post("/webhook")
async def receive_message(
    request: Request,
    db: Session = Depends(get_db)
):
    body = await request.json()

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
                
                # LA CORRECCIÓN: Asignamos el colegio manualmente para el Webhook de Meta
                tenant_id_real = 1 

                # --- 1. MODO ENCUESTA (CON DESBLOQUEO AUTOMÁTICO) ---
                if estado_actual.startswith("ENCUESTA_TICKET_"):
                    ticket_id = int(estado_actual.split("_")[2])
                    
                    if texto_recibido in ["1", "2", "3", "4", "5"]:
                        nueva_encuesta = Survey(ticket_id=ticket_id, rating=int(texto_recibido))
                        db.add(nueva_encuesta)
                        db.commit()
                        enviar_mensaje_whatsapp(numero_usuario, "¡Gracias por tu calificación! Nos ayuda a mejorar. 🦊", id_mensaje_entrante)
                        sesiones_whatsapp[numero_usuario] = "MENU_PRINCIPAL"
                        return {"status": "success", "message": "Encuesta guardada"}
                    else:
                        # Si no responde 1-5, asumimos que necesita un nuevo soporte y liberamos la sesión
                        sesiones_whatsapp[numero_usuario] = "MENU_PRINCIPAL"
                        estado_actual = "MENU_PRINCIPAL"

                # --- 2. MENU PRINCIPAL DINÁMICO ---
                if estado_actual == "MENU_PRINCIPAL":
                    categorias_db = db.query(Category).filter(Category.tenant_id == tenant_id_real).all()
                    
                    if not categorias_db:
                        enviar_mensaje_whatsapp(numero_usuario, "No hay áreas de soporte configuradas. Contacta al administrador.", id_mensaje_entrante)
                        return {"status": "success"}

                    if texto_recibido.isdigit():
                        indice = int(texto_recibido) - 1
                        if 0 <= indice < len(categorias_db):
                            categoria_seleccionada = categorias_db[indice]
                            respuesta = f"Has seleccionado *{categoria_seleccionada.name}*.\n\n📍 *Paso 1/2:* Escribe el *Salón, Oficina o Área* donde te encuentras (ej. Salón 204, Rectoría, Primaria):"
                            sesiones_whatsapp[numero_usuario] = f"ESPERANDO_UBICACION_{categoria_seleccionada.id}"
                            enviar_mensaje_whatsapp(numero_usuario, respuesta, id_mensaje_entrante)
                            return {"status": "success"}
                    
                    texto_menu = "¡Hola! Soy *Zyncro HelpDesk* 🦊.\n\n¿En qué te puedo ayudar hoy? Escribe el *número* de la opción deseada:\n\n"
                    for idx, cat in enumerate(categorias_db):
                        texto_menu += f"{idx + 1}️⃣ {cat.name}\n"
                        
                    enviar_mensaje_whatsapp(numero_usuario, texto_menu, id_mensaje_entrante)

                # --- 2.5 CAPTURA DE UBICACIÓN PARA REPORTES ---
                elif estado_actual.startswith("ESPERANDO_UBICACION_"):
                    categoria_id = int(estado_actual.split("_")[2])
                    ubicacion_limpia = mensaje_info.get("text", {}).get("body", "").strip()
                    
                    sesiones_whatsapp[numero_usuario] = f"ESPERANDO_TICKET_{categoria_id}|{ubicacion_limpia}"
                    enviar_mensaje_whatsapp(
                        numero_usuario, 
                        f"📍 Ubicación registrada: *{ubicacion_limpia}*.\n\n📝 *Paso 2/2:* Ahora describe brevemente el problema o falla:", 
                        id_mensaje_entrante
                    )

                # --- 3. CREACIÓN Y DISPATCH DE TICKET ---
                elif estado_actual.startswith("ESPERANDO_TICKET_"):
                    datos_sesion = estado_actual.replace("ESPERANDO_TICKET_", "").split("|")
                    categoria_id = int(datos_sesion[0])
                    ubicacion_usuario = datos_sesion[1] if len(datos_sesion) > 1 else "General"

                    categoria_obj = db.query(Category).filter(Category.id == categoria_id).first()
                    titulo_ticket = categoria_obj.name if categoria_obj else "Soporte General"

                    agente_asignado = asignar_ticket_automaticamente(db, tenant_id_real, categoria_id)
                    
                    nuevo_ticket = Ticket(
                        tenant_id=tenant_id_real,
                        category_id=categoria_id,
                        assigned_agent_id=agente_asignado,
                        title=titulo_ticket,
                        description= f"[{ubicacion_usuario}] - {texto_recibido}",
                        contact_phone=numero_usuario,
                        status="open"
                    )
                    # Si ya agregaste location a models.py, también se guardará en su columna propia
                    if hasattr(nuevo_ticket, "location"):
                        nuevo_ticket.location = ubicacion_usuario

                    db.add(nuevo_ticket)
                    db.commit()
                    db.refresh(nuevo_ticket)
                    
                    mensaje_recepcion = f"✅ Reporte registrado en *{ubicacion_usuario}* para *{titulo_ticket}* (Ticket #{nuevo_ticket.id})."
                    enviar_mensaje_whatsapp(numero_usuario, mensaje_recepcion, id_mensaje_entrante)

                    if agente_asignado:
                        agente = db.query(User).filter(User.id == agente_asignado).first()
                        nombre_agente = agente.name if agente.name else agente.email.split('@')[0].capitalize()
                        enviar_mensaje_whatsapp(numero_usuario, f"👤 Asignado al agente *{nombre_agente}*.", id_mensaje_entrante)
                    else:
                        enviar_mensaje_whatsapp(numero_usuario, "⏳ Todos nuestros agentes están ocupados. Tu ticket está en cola prioritaria.", id_mensaje_entrante)

                    sesiones_whatsapp[numero_usuario] = "MENU_PRINCIPAL"
                    
            return {"status": "success", "message": "Procesado"}
        
        elif "statuses" in value:
            return {"status": "success", "message": "Ignorado pacificamente"}
            
        return {"status": "ignored"}

    except Exception as e:
        db.rollback()
        print(f"Error procesando el mensaje: {e}", flush=True)
        return {"status": "error"}