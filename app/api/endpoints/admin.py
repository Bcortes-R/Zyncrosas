# app/api/endpoints/admin.py
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Category, AgentCategoryPriority, Ticket
from app.schemas.admin_schemas import CategoryCreate, PriorityCreate

router = APIRouter()

@router.post("/categories")
def create_category(cat_in: CategoryCreate, db: Session = Depends(get_db)):
    nueva_categoria = Category(name=cat_in.name, tenant_id=cat_in.tenant_id)
    db.add(nueva_categoria)
    db.commit()
    return {"mensaje": "Categoría creada"}

@router.post("/priorities")
def assign_priority(prio_in: PriorityCreate, db: Session = Depends(get_db)):
    nueva_prioridad = AgentCategoryPriority(
        agent_id=prio_in.agent_id, category_id=prio_in.category_id,
        prioridad=prio_in.prioridad, max_tickets_simultaneos=prio_in.max_tickets_simultaneos
    )
    db.add(nueva_prioridad)
    db.commit()
    return {"mensaje": "Prioridad asignada"}

# --- NUEVO: Endpoint para cerrar el ticket y enviar CSAT ---
@router.post("/tickets/{ticket_id}/close")
def close_ticket(ticket_id: int, db: Session = Depends(get_db)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    
    ticket.status = "closed"
    db.commit()
    
    # Importamos la función de envío de WhatsApp
    from app.api.endpoints.whatsapp import enviar_mensaje_whatsapp
    
    # Disparamos la encuesta de satisfacción
    mensaje_cierre = (
        f"✅ Tu ticket #{ticket.id} sobre *{ticket.title}* ha sido resuelto por nuestro equipo de sistemas.\n\n"
        "Para ayudarnos a mejorar, ¿cómo calificarías el servicio recibido del 1 al 5? 🦊"
    )
    enviar_mensaje_whatsapp(ticket.description, mensaje_cierre) # Asumiendo que guardamos el número en description por ahora
    
    return {"mensaje": "Ticket cerrado y usuario notificado"}

# --- ACTUALIZADO: Dashboard con Tabla de Tickets ---
@router.get("/dashboard", response_class=HTMLResponse)
def get_admin_dashboard(db: Session = Depends(get_db)):
    tickets_abiertos = db.query(Ticket).filter(Ticket.status == "open").all()
    cantidad_abiertos = len(tickets_abiertos)
    
    # Generamos las filas de la tabla dinámicamente
    filas_tabla = ""
    for t in tickets_abiertos:
        filas_tabla += f"""
        <tr>
            <td style="padding: 10px; border-bottom: 1px solid #ddd;">#{t.id}</td>
            <td style="padding: 10px; border-bottom: 1px solid #ddd;">{t.title}</td>
            <td style="padding: 10px; border-bottom: 1px solid #ddd;">{t.description}</td>
            <td style="padding: 10px; border-bottom: 1px solid #ddd;">
                <button onclick="cerrarTicket({t.id})" style="background-color: #e67e22; color: white; border: none; padding: 5px 10px; border-radius: 4px; cursor: pointer;">Resolver</button>
            </td>
        </tr>
        """
    
    html_content = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <title>Zyncro Admin | Liceo de Colombia Bilingüe</title>
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, sans-serif; background-color: #f4f7f6; margin: 0; }}
            .sidebar {{ height: 100vh; width: 250px; background-color: #2c3e50; color: white; position: fixed; padding-top: 20px; }}
            .sidebar h2 {{ text-align: center; color: #e67e22; }}
            .content {{ margin-left: 250px; padding: 20px; }}
            .card {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 4px 8px rgba(0,0,0,0.1); width: 300px; margin-bottom: 20px; }}
            table {{ width: 100%; border-collapse: collapse; background: white; box-shadow: 0 4px 8px rgba(0,0,0,0.1); }}
            th {{ background-color: #2c3e50; color: white; padding: 10px; text-align: left; }}
        </style>
        <script>
            async function cerrarTicket(id) {{
                const response = await fetch(`/api/admin/tickets/${{id}}/close`, {{ method: 'POST' }});
                if(response.ok) {{
                    alert('Ticket cerrado exitosamente. El usuario ha sido notificado.');
                    location.reload();
                }} else {{
                    alert('Error al cerrar el ticket');
                }}
            }}
        </script>
    </head>
    <body>
        <div class="sidebar">
            <h2>🦊 Zyncro SaaS</h2>
        </div>
        <div class="content">
            <h1>Panel de Administración</h1>
            <div class="card">
                <h3>Tickets Abiertos</h3>
                <h1 style="color: #e67e22;">{cantidad_abiertos}</h1>
            </div>
            
            <h2>Gestión de Incidentes</h2>
            <table>
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>Categoría</th>
                        <th>Detalle / Contacto</th>
                        <th>Acción</th>
                    </tr>
                </thead>
                <tbody>
                    {filas_tabla}
                </tbody>
            </table>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content, status_code=200)