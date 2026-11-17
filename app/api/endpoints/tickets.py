from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Ticket
from app.schemas.admin_schemas import TicketStatusUpdate

# ¡Importante!: Agregamos sesiones_whatsapp a la importación
from app.api.endpoints.whatsapp import enviar_mensaje_whatsapp, sesiones_whatsapp

router = APIRouter()

@router.put("/{ticket_id}/status")
def update_ticket_status(ticket_id: int, update_data: TicketStatusUpdate, db: Session = Depends(get_db)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")

    ticket.status = update_data.status
    numero_usuario = ticket.contact_phone
    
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
            mensaje = (
                f"✅ Tu ticket #{ticket.id} ha sido SOLUCIONADO.\n\n"
                "Para ayudarnos a mejorar, ¿cómo calificarías el servicio recibido?\n"
                "Responde únicamente con un número del *1* (Pésimo) al *5* (Excelente)."
            )
            enviar_mensaje_whatsapp(numero_usuario, mensaje)
            
            # MAGIA DE LA ENCUESTA: Le decimos al Bot que el próximo mensaje de este usuario es una calificación
            sesiones_whatsapp[numero_usuario] = f"ENCUESTA_TICKET_{ticket.id}"
            
    except Exception as e:
        print(f"❌ Error interno enviando notificación de estado: {e}", flush=True)
        
    db.commit()
    return {"mensaje": f"Estado del ticket actualizado a {update_data.status}"}