from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from collections import Counter

from app.core.database import get_db
from app.models.models import Category, AgentCategoryPriority, Ticket, User, Survey

router = APIRouter()

# --- 1. ESQUEMAS DE ENTRADA (PYDANTIC) ---
class CategoryCreate(BaseModel):
    name: str
    tenant_id: int = 1

class CategoryPrioritySchema(BaseModel):
    category_id: int
    prioridad: int
    max_tickets: int = 5

class AgentCreate(BaseModel):
    name: str
    email: str
    password: str
    tenant_id: int = 1
    categories: List[CategoryPrioritySchema]

class AgentUpdate(BaseModel):
    name: str
    email: str
    password: Optional[str] = None
    categories: List[CategoryPrioritySchema]


# --- 2. RUTAS DE CATEGORÍAS ---
@router.post("/categories")
def create_category(cat_in: CategoryCreate, db: Session = Depends(get_db)):
    nueva_categoria = Category(name=cat_in.name, tenant_id=cat_in.tenant_id)
    db.add(nueva_categoria)
    db.commit()
    return {"mensaje": "Categoría creada exitosamente"}

@router.delete("/categories/{cat_id}")
def delete_category(cat_id: int, db: Session = Depends(get_db)):
    categoria = db.query(Category).filter(Category.id == cat_id).first()
    if not categoria:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")
    try:
        db.delete(categoria)
        db.commit()
        return {"mensaje": "Categoría eliminada exitosamente"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail="No se puede borrar una categoría que ya tiene tickets o agentes asignados.")


# --- 3. RUTAS DE AGENTES, EDICIÓN Y SUSPENSIÓN ---
@router.post("/agents")
def create_agent(agent_in: AgentCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == agent_in.email).first():
        raise HTTPException(status_code=400, detail="El correo ya está registrado")
        
    nuevo_agente = User(
        name=agent_in.name,
        email=agent_in.email,
        hashed_password=agent_in.password,
        role="agent",
        tenant_id=agent_in.tenant_id,
        is_active=True
    )
    db.add(nuevo_agente)
    db.commit()
    db.refresh(nuevo_agente)

    for cat in agent_in.categories:
        vinculacion = AgentCategoryPriority(
            agent_id=nuevo_agente.id,
            category_id=cat.category_id,
            prioridad=cat.prioridad,
            max_tickets_simultaneos=cat.max_tickets
        )
        db.add(vinculacion)
    
    db.commit()
    return {"mensaje": "Agente creado exitosamente con sus reglas de prioridad.", "id": nuevo_agente.id}

@router.put("/agents/{agent_id}")
def update_agent(agent_id: int, agent_in: AgentUpdate, db: Session = Depends(get_db)):
    agente = db.query(User).filter(User.id == agent_id, User.role == "agent").first()
    if not agente:
        raise HTTPException(status_code=404, detail="Agente no encontrado")

    agente.name = agent_in.name
    agente.email = agent_in.email
    if agent_in.password and agent_in.password.strip():
        agente.hashed_password = agent_in.password.strip()

    db.query(AgentCategoryPriority).filter(AgentCategoryPriority.agent_id == agent_id).delete()
    for cat in agent_in.categories:
        vinculacion = AgentCategoryPriority(
            agent_id=agent_id,
            category_id=cat.category_id,
            prioridad=cat.prioridad,
            max_tickets_simultaneos=cat.max_tickets
        )
        db.add(vinculacion)

    db.commit()
    return {"mensaje": "Agente y reglas de prioridad actualizados correctamente"}

@router.put("/agents/{agent_id}/toggle")
def toggle_agent_status(agent_id: int, db: Session = Depends(get_db)):
    agente = db.query(User).filter(User.id == agent_id, User.role == "agent").first()
    if not agente:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    
    estado_actual = getattr(agente, "is_active", True)
    agente.is_active = False if estado_actual else True
    db.commit()
    return {"mensaje": "Estado del agente actualizado", "is_active": agente.is_active}

@router.delete("/agents/{agent_id}")
def delete_agent(agent_id: int, db: Session = Depends(get_db)):
    agente = db.query(User).filter(User.id == agent_id, User.role == "agent").first()
    if not agente:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    
    db.query(AgentCategoryPriority).filter(AgentCategoryPriority.agent_id == agent_id).delete()
    db.delete(agente)
    db.commit()
    return {"mensaje": "Técnico y sus reglas de Dispatch eliminados exitosamente"}


# --- 4. RUTA DEL DASHBOARD, HISTORIAL SLA Y ANALÍTICA BI ---
@router.get("/dashboard")
def get_admin_dashboard(db: Session = Depends(get_db)):
    tenant_id_actual = 1 
    
    todos_tickets = db.query(Ticket).filter(Ticket.tenant_id == tenant_id_actual).order_by(Ticket.id.desc()).all()
    tickets_activos = [t for t in todos_tickets if t.status in ["open", "En proceso", "En espera"]]
    tickets_cerrados = [t for t in todos_tickets if t.status == "Solucionado"]
    
    categorias = db.query(Category).filter(Category.tenant_id == tenant_id_actual).all()
    agentes = db.query(User).filter(User.tenant_id == tenant_id_actual, User.role == "agent").all()
    reglas = db.query(AgentCategoryPriority).all()
    encuestas = db.query(Survey).all()

    mapa_encuestas = {s.ticket_id: s.rating for s in encuestas}
    mapa_categorias = {c.id: c.name for c in categorias}
    
    # A. Armar lista de agentes con sus reglas
    agentes_completos = []
    for a in agentes:
        reglas_agente = [
            {
                "category_id": r.category_id,
                "prioridad": r.prioridad,
                "max_tickets": r.max_tickets_simultaneos
            }
            for r in reglas if r.agent_id == a.id
        ]
        agentes_completos.append({
            "id": a.id,
            "name": a.name,
            "email": a.email,
            "is_active": getattr(a, "is_active", True) if getattr(a, "is_active", True) is not None else True,
            "categories": reglas_agente
        })

    # B. Armar historial de tickets solucionados con cálculo de tiempos SLA
    historial_data = []
    tiempos_solucion_lista = []

    for t in tickets_cerrados:
        creado = getattr(t, "created_at", None)
        iniciado = getattr(t, "started_at", None)
        resuelto = getattr(t, "resolved_at", None)

        t_respuesta_min = None
        t_solucion_min = None

        if creado and iniciado:
            t_respuesta_min = max(0, round((iniciado - creado).total_seconds() / 60, 1))
        if creado and resuelto:
            t_solucion_min = max(0, round((resuelto - creado).total_seconds() / 60, 1))
            tiempos_solucion_lista.append(t_solucion_min)

        ubicacion_limpia = getattr(t, "location", None) or "No especificada"
        if ubicacion_limpia == "No especificada" and t.description and t.description.startswith("[") and "]" in t.description:
            ubicacion_limpia = t.description.split("]")[0].replace("[", "").strip()

        historial_data.append({
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "location": ubicacion_limpia,
            "status": t.status,
            "contact_phone": t.contact_phone,
            "category_id": t.category_id,
            "assigned_agent_id": t.assigned_agent_id,
            "created_at": creado.isoformat() if creado else None,
            "started_at": iniciado.isoformat() if iniciado else None,
            "resolved_at": resuelto.isoformat() if resuelto else None,
            "tiempo_respuesta_min": t_respuesta_min,
            "tiempo_solucion_min": t_solucion_min,
            "rating": mapa_encuestas.get(t.id, None)
        })

    # C. Calcular indicadores BI (Por Categoría, Por Ubicación y Satisfacción CSAT)
    conteo_cat = Counter()
    ubicaciones_detalle = {}

    for t in todos_tickets:
        nombre_cat = mapa_categorias.get(t.category_id, t.title or "Sin Categoría")
        conteo_cat[nombre_cat] += 1

        loc = getattr(t, "location", None) or "No especificada"
        if loc == "No especificada" and t.description and t.description.startswith("[") and "]" in t.description:
            loc = t.description.split("]")[0].replace("[", "").strip()

        loc_key = loc.strip().title() if loc else "No Especificada"
        if loc_key not in ubicaciones_detalle:
            ubicaciones_detalle[loc_key] = Counter()
        ubicaciones_detalle[loc_key][nombre_cat] += 1

    por_categoria = [{"name": k, "total": v} for k, v in conteo_cat.most_common()]

    por_ubicacion = []
    for loc_name, counter_fallas in ubicaciones_detalle.items():
        total_loc = sum(counter_fallas.values())
        falla_top = counter_fallas.most_common(1)[0][0] if counter_fallas else "N/A"
        por_ubicacion.append({
            "location": loc_name,
            "total": total_loc,
            "falla_principal": falla_top
        })
    por_ubicacion.sort(key=lambda x: x["total"], reverse=True)

    calificaciones_validas = [s.rating for s in encuestas if s.rating is not None]
    csat_promedio = round(sum(calificaciones_validas) / len(calificaciones_validas), 2) if calificaciones_validas else 0.0
    dist_estrellas = {str(i): calificaciones_validas.count(i) for i in range(1, 6)}
    promedio_sla_min = round(sum(tiempos_solucion_lista) / len(tiempos_solucion_lista), 1) if tiempos_solucion_lista else 0.0

    return {
        "tickets": [
            {
                "id": t.id, 
                "title": t.title, 
                "description": t.description,
                "location": getattr(t, "location", "No especificada"),
                "status": t.status, 
                "contact_phone": t.contact_phone,
                "category_id": t.category_id,
                "assigned_agent_id": t.assigned_agent_id,
                "created_at": t.created_at.isoformat() if getattr(t, "created_at", None) else None,
                "started_at": t.started_at.isoformat() if getattr(t, "started_at", None) else None
            } for t in tickets_activos
        ],
        "historial": historial_data,
        "metricas": {
            "total_tickets": len(todos_tickets),
            "activos": len(tickets_activos),
            "solucionados": len(tickets_cerrados),
            "csat_promedio": csat_promedio,
            "total_encuestas": len(calificaciones_validas),
            "distribucion_estrellas": dist_estrellas,
            "promedio_solucion_min": promedio_sla_min,
            "por_categoria": por_categoria,
            "por_ubicacion": por_ubicacion
        },
        "categorias": [{"id": c.id, "name": c.name} for c in categorias],
        "agentes": agentes_completos
    }