from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Category, AgentCategoryPriority, Ticket, User
from app.schemas.admin_schemas import CategoryCreate, PriorityCreate, AgentCreate

router = APIRouter()

@router.post("/categories")
def create_category(cat_in: CategoryCreate, db: Session = Depends(get_db)):
    nueva_categoria = Category(name=cat_in.name, tenant_id=cat_in.tenant_id)
    db.add(nueva_categoria)
    db.commit()
    return {"mensaje": "Categoría creada exitosamente"}

@router.post("/agents")
def create_agent(agent_in: AgentCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == agent_in.email).first():
        raise HTTPException(status_code=400, detail="El correo ya está registrado")
        
    nuevo_agente = User(
        name=agent_in.name,
        email=agent_in.email,
        hashed_password=agent_in.password,
        role="agent",
        tenant_id=agent_in.tenant_id
    )
    db.add(nuevo_agente)
    db.commit()
    return {"mensaje": "Agente creado exitosamente"}

@router.post("/priorities")
def assign_priority(prio_in: PriorityCreate, db: Session = Depends(get_db)):
    existe = db.query(AgentCategoryPriority).filter(
        AgentCategoryPriority.agent_id == prio_in.agent_id,
        AgentCategoryPriority.category_id == prio_in.category_id
    ).first()
    
    if existe:
        existe.prioridad = prio_in.prioridad
        existe.max_tickets_simultaneos = prio_in.max_tickets_simultaneos
    else:
        nueva_prioridad = AgentCategoryPriority(
            agent_id=prio_in.agent_id, 
            category_id=prio_in.category_id,
            prioridad=prio_in.prioridad, 
            max_tickets_simultaneos=prio_in.max_tickets_simultaneos
        )
        db.add(nueva_prioridad)
        
    db.commit()
    return {"mensaje": "Prioridad asignada correctamente"}

@router.get("/dashboard")
def get_admin_dashboard(db: Session = Depends(get_db)):
    tenant_id_actual = 1 
    
    tickets_activos = db.query(Ticket).filter(Ticket.status.in_(["open", "En proceso", "En espera"])).all()
    categorias = db.query(Category).filter(Category.tenant_id == tenant_id_actual).all()
    agentes = db.query(User).filter(User.tenant_id == tenant_id_actual, User.role == "agent").all()
    
    return {
        "tickets": [
            {
                "id": t.id, 
                "title": t.title, 
                "description": t.description, 
                "status": t.status, 
                "contact_phone": t.contact_phone
            } for t in tickets_activos
        ],
        "categorias": [{"id": c.id, "name": c.name} for c in categorias],
        "agentes": [{"id": a.id, "name": a.name, "email": a.email} for a in agentes]
    }

from app.models.models import Category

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
        raise HTTPException(status_code=400, detail="No se puede borrar una categoría que ya tiene tickets asignados.")