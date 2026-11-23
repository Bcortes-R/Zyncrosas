import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Ticket
from app.schemas.admin_schemas import TicketStatusUpdate, TicketMessageCreate
from app.api.endpoints.whatsapp import enviar_mensaje_whatsapp, sesiones_whatsapp
from app.services.assignment import asignar_tickets_en_cola

router = APIRouter()


def _parse_agent_messages(raw_value):
    if not raw_value:
        return []
    try:
        data = json.loads(raw_value)
        return data if isinstance(data, list) else []
    except Exception:
        return []


@router.put("/{ticket_id}/status")
def update_ticket_status(ticket_id: int, update_data: TicketStatusUpdate, db: Session = Depends(get_db)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")

    ahora = datetime.utcnow()
    ticket.status = update_data.status
    numero_usuario = ticket.contact_phone
    nota_limpia = update_data.nota_solucion.strip() if update_data.nota_solucion else None

    # Registro automático de tiempos para trazabilidad (SLA)
    if update_data.status == "En proceso" and not getattr(ticket, "started_at", None):
        ticket.started_at = ahora
    elif update_data.status == "Solucionado":
        if not getattr(ticket, "started_at", None):
            ticket.started_at = getattr(ticket, "created_at", None) or ahora
        ticket.resolved_at = ahora
        if nota_limpia and hasattr(ticket, "resolution_note"):
            ticket.resolution_note = nota_limpia
    
    # Bloque TRY-EXCEPT para que un fallo en WhatsApp no impida guardar el ticket en la BD
    try:
        if update_data.status == "En proceso" and numero_usuario:
            mensaje = f"⚙️ Tu ticket #{ticket.id} sobre '{ticket.title}' está ahora EN PROCESO de revisión por nuestro equipo de sistemas."
            enviar_mensaje_whatsapp(numero_usuario, mensaje)
            
        elif update_data.status == "En espera" and numero_usuario:
            motivo = update_data.motivo_espera if update_data.motivo_espera else "Revisión técnica."
            mensaje = f"⏸️ Tu ticket #{ticket.id} se encuentra EN ESPERA.\n\n*Motivo:* {motivo}"
            enviar_mensaje_whatsapp(numero_usuario, mensaje)
            
        elif update_data.status == "Solucionado" and numero_usuario:
            bloque_nota = f"*Nota de solución:*\n{nota_limpia}\n\n" if nota_limpia else ""
            mensaje = (
                f"✅ Tu ticket #{ticket.id} ({ticket.title}) ha sido SOLUCIONADO.\n\n"
                f"{bloque_nota}"
                "Para ayudarnos a mejorar, ¿cómo calificarías el servicio recibido?\n"
                "Responde únicamente con un número del *1* (Pésimo) al *5* (Excelente)."
            )
            enviar_mensaje_whatsapp(numero_usuario, mensaje)
            sesiones_whatsapp[numero_usuario] = f"ENCUESTA_TICKET_{ticket.id}"
            
    except Exception as e:
        print(f"❌ Error interno enviando notificación de estado: {e}", flush=True)
        
    db.commit()

    # Si el analista liberó cupo (Solucionado o En espera), asignamos automáticamente tickets en cola
    if update_data.status in ["Solucionado", "En espera"]:
        try:
            asignar_tickets_en_cola(db, ticket.tenant_id)
        except Exception as e:
            print(f"❌ Error rescatando tickets en cola: {e}", flush=True)

    return {"mensaje": f"Estado del ticket actualizado a {update_data.status}"}


@router.post("/{ticket_id}/message")
def send_unidirectional_message(ticket_id: int, msg_data: TicketMessageCreate, db: Session = Depends(get_db)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")

    if not ticket.contact_phone:
        raise HTTPException(status_code=400, detail="El ticket no tiene un número de WhatsApp asociado")

    texto_limpio = (msg_data.message or "").strip()
    if not texto_limpio:
        raise HTTPException(status_code=400, detail="El mensaje no puede estar vacío")

    remitente = (msg_data.sender_name or "Soporte Técnico").strip()
    texto_wa = (
        f"💬 *Mensaje sobre tu Ticket #{ticket.id}* ({ticket.title})\n"
        f"👤 *{remitente}:*\n\n"
        f"{texto_limpio}\n\n"
        "_Este es un mensaje informativo de seguimiento. Te avisaremos apenas finalice la atención._"
    )

    try:
        enviar_mensaje_whatsapp(ticket.contact_phone, texto_wa)
    except Exception as e:
        print(f"❌ Error enviando mensaje unidireccional en ticket #{ticket.id}: {e}", flush=True)
        raise HTTPException(status_code=500, detail="No se pudo enviar el mensaje por WhatsApp")

    mensajes_previos = _parse_agent_messages(getattr(ticket, "agent_messages", None))
    mensajes_previos.append({
        "sender": remitente,
        "text": texto_limpio,
        "sent_at": datetime.utcnow().isoformat()
    })

    if hasattr(ticket, "agent_messages"):
        ticket.agent_messages = json.dumps(mensajes_previos, ensure_ascii=False)
        db.commit()

    return {
        "mensaje": "Mensaje enviado correctamente al WhatsApp del usuario",
        "agent_messages": mensajes_previos
    }