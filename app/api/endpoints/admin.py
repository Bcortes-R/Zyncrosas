from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from collections import Counter
from app.services.assignment import asignar_tickets_en_cola
from app.core.database import get_db
from app.models.models import Category, AgentCategoryPriority, Ticket, User, Survey, Tenant

router = APIRouter()

# --- 1. ESQUEMAS DE ENTRADA (PYDANTIC) ---
class CategoryCreate(BaseModel):
    name: str
    tenant_id: int = 1

class CategoryPrioritySchema(BaseModel):
    category_id: int
    prioridad: int
    max_tickets: int = 2

class AgentCreate(BaseModel):
    name: str
    email: str
    password: str
    role: Optional[str] = "agent"
    tenant_id: int = 1
    categories: List[CategoryPrioritySchema] = []

class AgentUpdate(BaseModel):
    name: str
    email: str
    password: Optional[str] = None
    role: Optional[str] = "agent"
    categories: List[CategoryPrioritySchema] = []

class LoginSchema(BaseModel):
    email: str
    password: str

class BrandingUpdateSchema(BaseModel):
    name: str
    primary_color: str


# --- 1.5 RUTA DE AUTENTICACIÓN POR ROLES (NUEVO FASE C) ---
@router.post("/login")
def login_user(cred: LoginSchema, db: Session = Depends(get_db)):
    # Asegurar que exista al menos un Administrador principal para no bloquear el acceso inicial
    admin_existe = db.query(User).filter(User.role == "admin").first()
    if not admin_existe:
        admin_inicial = User(
            name="Mario Salamanca (Admin)",
            email="admin@lcb.edu.co",
            hashed_password="admin123",
            role="admin",
            tenant_id=1,
            is_active=True
        )
        db.add(admin_inicial)
        db.commit()

    usuario = db.query(User).filter(User.email == cred.email.strip()).first()
    if not usuario or usuario.hashed_password != cred.password:
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")

    return {
        "id": usuario.id,
        "name": usuario.name,
        "email": usuario.email,
        "role": usuario.role,
        "tenant_id": usuario.tenant_id,
        "is_active": getattr(usuario, "is_active", True)
    }


# --- 1.6 RUTA DE PERSONALIZACIÓN DE MARCA Y COLORES (NUEVO FASE C) ---
@router.put("/branding")
def update_tenant_branding(branding_in: BrandingUpdateSchema, db: Session = Depends(get_db)):
    tenant = db.query(Tenant).filter(Tenant.id == 1).first()
    if not tenant:
        tenant = Tenant(
            id=1,
            name=branding_in.name,
            subdomain="lcb",
            primary_color=branding_in.primary_color
        )
        db.add(tenant)
    else:
        tenant.name = branding_in.name
        if hasattr(tenant, "primary_color"):
            tenant.primary_color = branding_in.primary_color

    db.commit()
    return {
        "mensaje": "Personalización actualizada en tiempo real",
        "tenant": {
            "name": tenant.name,
            "primary_color": getattr(tenant, "primary_color", "#f97316")
        }
    }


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
    except Exception:
        db.rollback()
        raise HTTPException(status_code=400, detail="No se puede borrar una categoría que ya tiene tickets o agentes asignados.")


# --- 3. RUTAS DE AGENTES, EDICIÓN Y SUSPENSIÓN ---
@router.post("/agents")
def create_agent(agent_in: AgentCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == agent_in.email).first():
        raise HTTPException(status_code=400, detail="El correo ya está registrado")
        
    rol_usuario = agent_in.role if agent_in.role in ["agent", "admin"] else "agent"
    nuevo_agente = User(
        name=agent_in.name,
        email=agent_in.email,
        hashed_password=agent_in.password,
        role=rol_usuario,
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
    return {"mensaje": "Usuario creado exitosamente con sus reglas de prioridad.", "id": nuevo_agente.id}

@router.put("/agents/{agent_id}")
def update_agent(agent_id: int, agent_in: AgentUpdate, db: Session = Depends(get_db)):
    agente = db.query(User).filter(User.id == agent_id).first()
    if not agente:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    agente.name = agent_in.name
    agente.email = agent_in.email
    if agent_in.role in ["agent", "admin"]:
        agente.role = agent_in.role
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
    return {"mensaje": "Usuario y reglas de prioridad actualizados correctamente"}

@router.put("/agents/{agent_id}/toggle")
def toggle_agent_status(agent_id: int, db: Session = Depends(get_db)):
    agente = db.query(User).filter(User.id == agent_id).first()
    if not agente:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    
    estado_actual = getattr(agente, "is_active", True)
    agente.is_active = False if estado_actual else True
    db.commit()
    if agente.is_active:
        try:
            asignar_tickets_en_cola(db, agente.tenant_id)
        except Exception as e:
            print(f"❌ Error rescatando cola al reactivar agente: {e}", flush=True)
    return {"mensaje": "Estado del agente actualizado", "is_active": agente.is_active}

@router.delete("/agents/{agent_id}")
def delete_agent(agent_id: int, db: Session = Depends(get_db)):
    agente = db.query(User).filter(User.id == agent_id).first()
    if not agente:
        raise HTTPException(status_code=404, detail="Agente no encontrado")
    
    db.query(AgentCategoryPriority).filter(AgentCategoryPriority.agent_id == agent_id).delete()
    db.delete(agente)
    db.commit()
    return {"mensaje": "Técnico y sus reglas de Dispatch eliminados exitosamente"}


# --- 4. RUTA DEL DASHBOARD, HISTORIAL SLA, ANALÍTICA BI Y MARCA ---
@router.get("/dashboard")
def get_admin_dashboard(db: Session = Depends(get_db)):
    tenant_id_actual = 1 
    
    tenant_obj = db.query(Tenant).filter(Tenant.id == tenant_id_actual).first()
    tenant_info = {
        "id": tenant_id_actual,
        "name": tenant_obj.name if tenant_obj else "Liceo de Colombia",
        "primary_color": getattr(tenant_obj, "primary_color", "#f97316") or "#f97316" if tenant_obj else "#f97316"
    }
    
    todos_tickets = db.query(Ticket).filter(Ticket.tenant_id == tenant_id_actual).order_by(Ticket.id.desc()).all()
    tickets_activos = [t for t in todos_tickets if t.status in ["open", "En proceso", "En espera"]]
    tickets_cerrados = [t for t in todos_tickets if t.status == "Solucionado"]
    
    categorias = db.query(Category).filter(Category.tenant_id == tenant_id_actual).all()
    usuarios = db.query(User).filter(User.tenant_id == tenant_id_actual).all()
    reglas = db.query(AgentCategoryPriority).all()
    encuestas = db.query(Survey).all()

    mapa_encuestas = {s.ticket_id: s.rating for s in encuestas}
    mapa_categorias = {c.id: c.name for c in categorias}
    
    # A. Armar lista de agentes/usuarios con sus reglas
    agentes_completos = []
    for a in usuarios:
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
            "role": a.role,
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
        "tenant": tenant_info,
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