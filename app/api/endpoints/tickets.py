# app/api/endpoints/tickets.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Ticket
from app.schemas.admin_schemas import TicketStatusUpdate
from app.api.endpoints.whatsapp import enviar_mensaje_whatsapp

router = APIRouter()

@router.put("/{ticket_id}/status")
def update_ticket_status(ticket_id: int, update_data: TicketStatusUpdate, db: Session = Depends(get_db)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")

    ticket.status = update_data.status
    numero_usuario = ticket.contact_phone
    
    # Flujo de notificaciones hacia WhatsApp según el nuevo estado
    if update_data.status == "En proceso" and numero_usuario:
        mensaje = f"⚙️ Tu ticket #{ticket.id} sobre '{ticket.title}' está ahora EN PROCESO de revisión por nuestro equipo de sistemas."
        enviar_mensaje_whatsapp(numero_usuario, mensaje)
        
    elif update_data.status == "En espera" and numero_usuario:
        if not update_data.motivo_espera:
            raise HTTPException(status_code=400, detail="Debe enviar un motivo_espera para pausar el ticket.")
        mensaje = f"⏸️ Tu ticket #{ticket.id} se encuentra EN ESPERA.\n\n*Motivo:* {update_data.motivo_espera}"
        enviar_mensaje_whatsapp(numero_usuario, mensaje)
        
    elif update_data.status == "Solucionado" and numero_usuario:
        mensaje = (
            f"✅ Tu ticket #{ticket.id} ha sido SOLUCIONADO.\n\n"
            "Para ayudarnos a mejorar, ¿cómo calificarías el servicio recibido?\n"
            "Responde únicamente con un número del *1* (Malo) al *5* (Excelente)."
        )
        enviar_mensaje_whatsapp(numero_usuario, mensaje)
        # Nota: En la siguiente iteración de whatsapp.py agregaremos el estado "ESPERANDO_ENCUESTA" para atrapar este número.
        
    db.commit()
    return {"mensaje": f"Estado del ticket actualizado a {update_data.status}"}