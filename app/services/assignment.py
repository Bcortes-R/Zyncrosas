import random
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from app.models.models import User, AgentCategoryPriority, Ticket

MAX_TICKETS_GLOBAL = 2


def asignar_ticket_automaticamente(db: Session, tenant_id: int, category_id: int):
    """
    Algoritmo de asignación (Dispatch) inteligente:
    1. Busca todos los agentes activos asignados a la categoría solicitada.
    2. Cuenta cuántos tickets activos ('open' o 'En proceso') tiene cada uno en CUALQUIER categoría
       ('En espera' NO suma al tope).
    3. Filtra a los agentes que ya alcanzaron el tope global máximo de 2 tickets simultáneos.
    4. Ordena por prioridad (1 es mejor), luego menor carga actual y desempata aleatoriamente.
    5. Retorna el ID del agente ideal o None si todos están saturados o suspendidos.
    """
    
    # 1. Obtenemos a todos los agentes HABILITADOS que atienden esta categoría en este Tenant
    agentes_habilitados = db.query(AgentCategoryPriority).join(User).filter(
        AgentCategoryPriority.category_id == category_id,
        User.tenant_id == tenant_id,
        User.role == 'agent',
        or_(User.is_active == True, User.is_active.is_(None))
    ).all()
    
    if not agentes_habilitados:
        return None # No hay agentes habilitados para esta categoría
    
    candidatos = []
    
    # 2. Evaluamos la carga global de trabajo de cada agente (sin importar la categoría)
    for vinculacion in agentes_habilitados:
        agente_id = vinculacion.agent_id
        
        # Contamos cuántos tickets activos tiene este agente ('En espera' NO cuenta)
        carga_actual = db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_agent_id == agente_id,
            Ticket.status.in_(['open', 'En proceso'])
        ).scalar() or 0
        
        # 3. Verificamos el tope global máximo de 2 tickets simultáneos
        limite_efectivo = min(vinculacion.max_tickets_simultaneos or MAX_TICKETS_GLOBAL, MAX_TICKETS_GLOBAL)
        if carga_actual < limite_efectivo:
            candidatos.append({
                "agent_id": agente_id,
                "prioridad": vinculacion.prioridad,
                "carga": carga_actual
            })
            
    if not candidatos:
        return None # Todos los agentes están a tope de capacidad (2 activos)
    
    # 4. Desempate: Prioridad -> Menor carga actual -> Aleatorio si empatan en prioridad y carga
    candidatos_ordenados = sorted(
        candidatos,
        key=lambda x: (x["prioridad"], x["carga"], random.random())
    )
    
    # 5. Retornamos el ID del agente ideal
    return candidatos_ordenados[0]["agent_id"]


def asignar_tickets_en_cola(db: Session, tenant_id: int):
    """
    Revisa los tickets abiertos sin agente asignado (en orden del más antiguo al más nuevo)
    y los asigna automáticamente apenas un analista libera un cupo.
    """
    tickets_pendientes = db.query(Ticket).filter(
        Ticket.tenant_id == tenant_id,
        Ticket.assigned_agent_id.is_(None),
        Ticket.status == 'open'
    ).order_by(Ticket.id.asc()).all()

    if not tickets_pendientes:
        return 0

    # Importación diferida para evitar importaciones circulares con whatsapp.py
    from app.api.endpoints.whatsapp import enviar_mensaje_whatsapp

    rescatados = 0
    for ticket in tickets_pendientes:
        if not ticket.category_id:
            continue

        agente_id = asignar_ticket_automaticamente(db, tenant_id, ticket.category_id)
        if agente_id:
            ticket.assigned_agent_id = agente_id
            db.commit()  # Guardamos de inmediato para que el siguiente ticket de la cola vea la nueva carga
            rescatados += 1

            # Avisamos al usuario por WhatsApp que su ticket salió de la cola
            if ticket.contact_phone:
                try:
                    agente = db.query(User).filter(User.id == agente_id).first()
                    nombre_agente = agente.name if (agente and agente.name) else "un agente de soporte"
                    mensaje = (
                        f"👤 ¡Buenas noticias! Tu ticket en cola #{ticket.id} ({ticket.title}) "
                        f"acaba de ser asignado a nuestro agente *{nombre_agente}* y pronto será atendido."
                    )
                    enviar_mensaje_whatsapp(ticket.contact_phone, mensaje)
                except Exception as e:
                    print(f"❌ Error notificando rescate de ticket #{ticket.id}: {e}", flush=True)

    return rescatados