from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from app.models.models import User, AgentCategoryPriority, Ticket

def asignar_ticket_automaticamente(db: Session, tenant_id: int, category_id: int):
    """
    Algoritmo de asignación (Dispatch) inteligente:
    1. Busca todos los agentes activos asignados a la categoría solicitada.
    2. Cuenta cuántos tickets activos ('open' o 'En proceso') tiene cada uno.
    3. Filtra a los agentes que ya superaron su límite máximo de tickets simultáneos.
    4. Ordena a los agentes disponibles primero por 'prioridad' (1 es la mejor) y luego por su carga actual.
    5. Retorna el ID del agente ideal o None si todos están saturados o suspendidos.
    """
    
    # 1. Obtenemos a todos los agentes HABILITADOS que atienden esta categoría en este Tenant
    # Usamos or_(User.is_active == True, User.is_active.is_(None)) por seguridad con registros antiguos
    agentes_habilitados = db.query(AgentCategoryPriority).join(User).filter(
        AgentCategoryPriority.category_id == category_id,
        User.tenant_id == tenant_id,
        User.role == 'agent',
        or_(User.is_active == True, User.is_active.is_(None))
    ).all()
    
    if not agentes_habilitados:
        return None # No hay agentes habilitados para esta categoría
    
    candidatos = []
    
    # 2. Evaluamos la carga de trabajo de cada agente
    for vinculacion in agentes_habilitados:
        agente_id = vinculacion.agent_id
        
        # Contamos cuántos tickets activos tiene este agente
        carga_actual = db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_agent_id == agente_id,
            Ticket.status.in_(['open', 'En proceso'])
        ).scalar()
        
        # 3. Verificamos si tiene espacio para recibir más tickets
        if carga_actual < vinculacion.max_tickets_simultaneos:
            candidatos.append({
                "agent_id": agente_id,
                "prioridad": vinculacion.prioridad,
                "carga": carga_actual
            })
            
    if not candidatos:
        return None # Todos los agentes están a tope de capacidad
    
    # 4. Elegimos al ganador: Menor número de prioridad primero, y en caso de empate, el que tenga menos carga
    candidatos_ordenados = sorted(candidatos, key=lambda x: (x["prioridad"], x["carga"]))
    
    # 5. Retornamos el ID del agente ideal
    return candidatos_ordenados[0]["agent_id"]