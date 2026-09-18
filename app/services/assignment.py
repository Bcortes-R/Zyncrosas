# app/services/assignment.py
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.models import AgentCategoryPriority, Ticket

def asignar_ticket_automaticamente(db: Session, tenant_id: int, category_id: int) -> int:
    """
    Evalúa la carga de los agentes y devuelve el ID del agente ideal para el ticket.
    """
    # 1. Obtener los agentes de esta categoría ordenados por prioridad (1 es la mejor)
    agentes_disponibles = db.query(AgentCategoryPriority).filter(
        AgentCategoryPriority.category_id == category_id
    ).order_by(AgentCategoryPriority.prioridad.asc()).all()

    if not agentes_disponibles:
        return None # No hay agentes configurados para esta categoría

    # 2. Recorrer los agentes evaluando su carga actual
    for agente_prioridad in agentes_disponibles:
        agente_id = agente_prioridad.agent_id
        limite_tickets = agente_prioridad.max_tickets_simultaneos
        
        # 3. Contar cuántos tickets "abiertos" o "en progreso" tiene este agente
        tickets_activos = db.query(Ticket).filter(
            Ticket.tenant_id == tenant_id,
            Ticket.assigned_agent_id == agente_id,
            Ticket.status.in_(["open", "in_progress"])
        ).count()
        
        # 4. Si el agente aún tiene espacio, ¡es el elegido!
        if tickets_activos < limite_tickets:
            return agente_id
            
    # 5. Fallback: Si TODOS los agentes están al máximo de su capacidad,
    # se lo asignamos al agente principal (prioridad 1) para que no se quede en el limbo.
    return agentes_disponibles[0].agent_id