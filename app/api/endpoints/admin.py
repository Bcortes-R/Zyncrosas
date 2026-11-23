import json
from io import BytesIO
from datetime import datetime, timedelta
from collections import Counter
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from app.core.database import get_db
from app.models.models import Category, AgentCategoryPriority, Ticket, User, Survey, Tenant
from app.services.assignment import asignar_tickets_en_cola

router = APIRouter()


# --- HELPERS INTERNOS ---
def _parse_agent_messages(raw_value):
    if not raw_value:
        return []
    try:
        parsed = json.loads(raw_value)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _parse_rango_fechas_colombia(fecha_inicio: Optional[str], fecha_fin: Optional[str]):
    """
    Convierte fechas YYYY-MM-DD en hora Colombia (UTC-5) a límites UTC para filtrar en BD.
    """
    inicio_utc = None
    fin_utc = None
    if fecha_inicio:
        try:
            dt_ini = datetime.strptime(fecha_inicio.strip(), "%Y-%m-%d")
            inicio_utc = dt_ini + timedelta(hours=5)
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha_inicio inválido (use YYYY-MM-DD)")
    if fecha_fin:
        try:
            dt_fin = datetime.strptime(fecha_fin.strip(), "%Y-%m-%d")
            fin_utc = dt_fin.replace(hour=23, minute=59, second=59, microsecond=999999) + timedelta(hours=5)
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha_fin inválido (use YYYY-MM-DD)")
    return inicio_utc, fin_utc


def _formato_hora_colombia(dt: Optional[datetime]) -> str:
    if not dt:
        return "Sin registro"
    return (dt - timedelta(hours=5)).strftime("%Y-%m-%d %H:%M")


def _extraer_ubicacion(ticket: Ticket) -> str:
    loc = getattr(ticket, "location", None) or "No especificada"
    if loc == "No especificada" and ticket.description and ticket.description.startswith("[") and "]" in ticket.description:
        loc = ticket.description.split("]")[0].replace("[", "").strip()
    return loc.strip() if loc else "No especificada"


def _construir_analitica(db: Session, tenant_id: int, fecha_inicio: Optional[str] = None, fecha_fin: Optional[str] = None):
    inicio_utc, fin_utc = _parse_rango_fechas_colombia(fecha_inicio, fecha_fin)

    query_tickets = db.query(Ticket).filter(Ticket.tenant_id == tenant_id)
    if inicio_utc:
        query_tickets = query_tickets.filter(Ticket.created_at.isnot(None), Ticket.created_at >= inicio_utc)
    if fin_utc:
        query_tickets = query_tickets.filter(Ticket.created_at.isnot(None), Ticket.created_at <= fin_utc)

    todos_tickets = query_tickets.order_by(Ticket.id.desc()).all()
    tickets_activos = [t for t in todos_tickets if t.status in ["open", "En proceso", "En espera"]]
    tickets_cerrados = [t for t in todos_tickets if t.status == "Solucionado"]

    categorias = db.query(Category).filter(Category.tenant_id == tenant_id).all()
    usuarios = db.query(User).filter(User.tenant_id == tenant_id).all()
    encuestas = db.query(Survey).all()

    mapa_categorias = {c.id: c.name for c in categorias}
    mapa_usuarios = {u.id: u for u in usuarios}
    mapa_encuestas = {s.ticket_id: s.rating for s in encuestas}

    conteo_cat = Counter()
    ubicaciones_detalle = {}
    tiempos_respuesta_global = []
    tiempos_solucion_global = []
    calificaciones_periodo = []
    filas_detalle = []

    # Estadísticas por agente
    agentes_stats = {}
    for u in usuarios:
        if u.role == "agent":
            agentes_stats[u.id] = {
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "is_active": getattr(u, "is_active", True) if getattr(u, "is_active", True) is not None else True,
                "total_asignados": 0,
                "activos": 0,
                "solucionados": 0,
                "tiempos_respuesta": [],
                "tiempos_solucion": [],
                "ratings": []
            }

    for t in todos_tickets:
        nombre_cat = mapa_categorias.get(t.category_id, t.title or "Sin Categoría")
        conteo_cat[nombre_cat] += 1

        loc = _extraer_ubicacion(t)
        loc_key = loc.title() if loc else "No Especificada"
        if loc_key not in ubicaciones_detalle:
            ubicaciones_detalle[loc_key] = Counter()
        ubicaciones_detalle[loc_key][nombre_cat] += 1

        creado = getattr(t, "created_at", None)
        iniciado = getattr(t, "started_at", None)
        resuelto = getattr(t, "resolved_at", None)

        t_resp = max(0, round((iniciado - creado).total_seconds() / 60, 1)) if (creado and iniciado) else None
        t_sol = max(0, round((resuelto - creado).total_seconds() / 60, 1)) if (creado and resuelto) else None
        rating = mapa_encuestas.get(t.id, None)

        if t_resp is not None:
            tiempos_respuesta_global.append(t_resp)
        if t_sol is not None:
            tiempos_solucion_global.append(t_sol)
        if rating is not None:
            calificaciones_periodo.append(rating)

        agente_obj = mapa_usuarios.get(t.assigned_agent_id)
        nombre_agente = agente_obj.name if agente_obj else "Sin asignar (En cola)"

        if t.assigned_agent_id in agentes_stats:
            st = agentes_stats[t.assigned_agent_id]
            st["total_asignados"] += 1
            if t.status == "Solucionado":
                st["solucionados"] += 1
            else:
                st["activos"] += 1
            if t_resp is not None:
                st["tiempos_respuesta"].append(t_resp)
            if t_sol is not None:
                st["tiempos_solucion"].append(t_sol)
            if rating is not None:
                st["ratings"].append(rating)

        mensajes = _parse_agent_messages(getattr(t, "agent_messages", None))
        mensajes_txt = " | ".join(f"[{m.get('sender', 'Soporte')}]: {m.get('text', '')}" for m in mensajes)

        filas_detalle.append({
            "id": t.id,
            "created_at_col": _formato_hora_colombia(creado),
            "categoria": nombre_cat,
            "location": loc,
            "description": t.description,
            "contact_phone": t.contact_phone,
            "agente": nombre_agente,
            "status": t.status,
            "started_at_col": _formato_hora_colombia(iniciado),
            "resolved_at_col": _formato_hora_colombia(resuelto),
            "tiempo_respuesta_min": t_resp,
            "tiempo_solucion_min": t_sol,
            "rating": rating,
            "resolution_note": getattr(t, "resolution_note", None) or "",
            "mensajes_enviados": mensajes_txt
        })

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

    rendimiento_agentes = []
    for st in agentes_stats.values():
        rendimiento_agentes.append({
            "id": st["id"],
            "name": st["name"],
            "email": st["email"],
            "is_active": st["is_active"],
            "total_asignados": st["total_asignados"],
            "activos": st["activos"],
            "solucionados": st["solucionados"],
            "promedio_respuesta_min": round(sum(st["tiempos_respuesta"]) / len(st["tiempos_respuesta"]), 1) if st["tiempos_respuesta"] else 0.0,
            "promedio_solucion_min": round(sum(st["tiempos_solucion"]) / len(st["tiempos_solucion"]), 1) if st["tiempos_solucion"] else 0.0,
            "csat_promedio": round(sum(st["ratings"]) / len(st["ratings"]), 2) if st["ratings"] else 0.0,
            "total_encuestas": len(st["ratings"])
        })
    rendimiento_agentes.sort(key=lambda x: x["solucionados"], reverse=True)

    csat_promedio = round(sum(calificaciones_periodo) / len(calificaciones_periodo), 2) if calificaciones_periodo else 0.0
    dist_estrellas = {str(i): calificaciones_periodo.count(i) for i in range(1, 6)}
    promedio_resp_min = round(sum(tiempos_respuesta_global) / len(tiempos_respuesta_global), 1) if tiempos_respuesta_global else 0.0
    promedio_sla_min = round(sum(tiempos_solucion_global) / len(tiempos_solucion_global), 1) if tiempos_solucion_global else 0.0

    metricas = {
        "total_tickets": len(todos_tickets),
        "activos": len(tickets_activos),
        "solucionados": len(tickets_cerrados),
        "csat_promedio": csat_promedio,
        "total_encuestas": len(calificaciones_periodo),
        "distribucion_estrellas": dist_estrellas,
        "promedio_respuesta_min": promedio_resp_min,
        "promedio_solucion_min": promedio_sla_min,
        "por_categoria": por_categoria,
        "por_ubicacion": por_ubicacion
    }

    return metricas, rendimiento_agentes, filas_detalle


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


# --- 1.5 RUTA DE AUTENTICACIÓN POR ROLES ---
@router.post("/login")
def login_user(cred: LoginSchema, db: Session = Depends(get_db)):
    admin_existe = db.query(User).filter(User.email == "admin@lcb.edu.co").first()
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


# --- 1.6 RUTA DE PERSONALIZACIÓN DE MARCA Y COLORES ---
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


# --- 4. RUTA DEL DASHBOARD EN TIEMPO REAL ---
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

    historial_data = []
    for t in tickets_cerrados:
        creado = getattr(t, "created_at", None)
        iniciado = getattr(t, "started_at", None)
        resuelto = getattr(t, "resolved_at", None)

        t_respuesta_min = max(0, round((iniciado - creado).total_seconds() / 60, 1)) if (creado and iniciado) else None
        t_solucion_min = max(0, round((resuelto - creado).total_seconds() / 60, 1)) if (creado and resuelto) else None

        historial_data.append({
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "location": _extraer_ubicacion(t),
            "status": t.status,
            "contact_phone": t.contact_phone,
            "category_id": t.category_id,
            "assigned_agent_id": t.assigned_agent_id,
            "created_at": creado.isoformat() if creado else None,
            "started_at": iniciado.isoformat() if iniciado else None,
            "resolved_at": resuelto.isoformat() if resuelto else None,
            "tiempo_respuesta_min": t_respuesta_min,
            "tiempo_solucion_min": t_solucion_min,
            "rating": mapa_encuestas.get(t.id, None),
            "resolution_note": getattr(t, "resolution_note", None),
            "agent_messages": _parse_agent_messages(getattr(t, "agent_messages", None))
        })

    metricas, rendimiento_agentes, _ = _construir_analitica(db, tenant_id_actual)

    return {
        "tenant": tenant_info,
        "tickets": [
            {
                "id": t.id, 
                "title": t.title, 
                "description": t.description,
                "location": _extraer_ubicacion(t),
                "status": t.status, 
                "contact_phone": t.contact_phone,
                "category_id": t.category_id,
                "assigned_agent_id": t.assigned_agent_id,
                "created_at": t.created_at.isoformat() if getattr(t, "created_at", None) else None,
                "started_at": t.started_at.isoformat() if getattr(t, "started_at", None) else None,
                "resolution_note": getattr(t, "resolution_note", None),
                "agent_messages": _parse_agent_messages(getattr(t, "agent_messages", None))
            } for t in tickets_activos
        ],
        "historial": historial_data,
        "metricas": metricas,
        "rendimiento_agentes": rendimiento_agentes,
        "categorias": [{"id": c.id, "name": c.name} for c in categorias],
        "agentes": agentes_completos
    }


# --- 5. REPORTERÍA FILTRADA POR FECHAS (NUEVO BLOQUE 3) ---
@router.get("/reportes")
def get_reportes_filtrados(
    fecha_inicio: Optional[str] = Query(default=None),
    fecha_fin: Optional[str] = Query(default=None),
    db: Session = Depends(get_db)
):
    metricas, rendimiento_agentes, _ = _construir_analitica(db, 1, fecha_inicio, fecha_fin)
    return {
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin,
        "metricas": metricas,
        "rendimiento_agentes": rendimiento_agentes
    }


# --- 6. DESCARGA DE EXCEL MULTI-HOJA (.XLSX) (NUEVO BLOQUE 3) ---
@router.get("/export-excel")
def export_report_excel(
    fecha_inicio: Optional[str] = Query(default=None),
    fecha_fin: Optional[str] = Query(default=None),
    db: Session = Depends(get_db)
):
    tenant_id_actual = 1
    tenant_obj = db.query(Tenant).filter(Tenant.id == tenant_id_actual).first()
    tenant_name = tenant_obj.name if tenant_obj else "Zyncro HelpDesk"
    raw_color = (getattr(tenant_obj, "primary_color", "#1E293B") or "#1E293B").replace("#", "").strip()
    header_hex = raw_color.upper() if len(raw_color) == 6 else "1E293B"

    metricas, rendimiento_agentes, filas_detalle = _construir_analitica(db, tenant_id_actual, fecha_inicio, fecha_fin)

    wb = Workbook()
    header_fill = PatternFill(start_color=header_hex, end_color=header_hex, fill_type="solid")
    sub_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    bold_font = Font(bold=True, color="0F172A")

    def estilizar_cabecera(ws, fila=1):
        for cell in ws[fila]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

    def autoajustar_columnas(ws):
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val = str(cell.value) if cell.value is not None else ""
                if len(val) > max_len:
                    max_len = len(val)
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 14), 50)

    # HOJA 1: TICKETS Y TIEMPOS SLA
    ws1 = wb.active
    ws1.title = "Tickets y SLA"
    ws1.append([
        "ID Ticket", "Fecha Creación (COL)", "Categoría", "Ubicación / Salón",
        "Descripción", "Contacto WhatsApp", "Agente Asignado", "Estado",
        "Fecha En Proceso (COL)", "Fecha Solucionado (COL)",
        "Tiempo Respuesta (min)", "Tiempo Solución Total (min)",
        "Calificación CSAT", "Nota de Solución", "Mensajes Enviados"
    ])
    estilizar_cabecera(ws1, 1)

    for f in filas_detalle:
        ws1.append([
            f["id"],
            f["created_at_col"],
            f["categoria"],
            f["location"],
            f["description"],
            f["contact_phone"],
            f["agente"],
            f["status"],
            f["started_at_col"],
            f["resolved_at_col"],
            f["tiempo_respuesta_min"] if f["tiempo_respuesta_min"] is not None else "",
            f["tiempo_solucion_min"] if f["tiempo_solucion_min"] is not None else "",
            f["rating"] if f["rating"] is not None else "Sin responder",
            f["resolution_note"],
            f["mensajes_enviados"]
        ])
    autoajustar_columnas(ws1)

    # HOJA 2: RENDIMIENTO POR AGENTE
    ws2 = wb.create_sheet(title="Rendimiento Agentes")
    ws2.append([
        "Analista", "Correo", "Estado en Dispatch", "Total Asignados",
        "Activos", "Solucionados", "Prom. Respuesta (min)",
        "Prom. Solución (min)", "Satisfacción Promedio (CSAT)", "Encuestas Recibidas"
    ])
    estilizar_cabecera(ws2, 1)

    for ag in rendimiento_agentes:
        ws2.append([
            ag["name"],
            ag["email"],
            "Activo" if ag["is_active"] else "Suspendido",
            ag["total_asignados"],
            ag["activos"],
            ag["solucionados"],
            ag["promedio_respuesta_min"],
            ag["promedio_solucion_min"],
            ag["csat_promedio"],
            ag["total_encuestas"]
        ])
    autoajustar_columnas(ws2)

    # HOJA 3: RESUMEN GERENCIAL
    ws3 = wb.create_sheet(title="Resumen Gerencial")
    periodo_txt = f"{fecha_inicio or 'Inicio'} hasta {fecha_fin or 'Hoy'}"
    ws3.append([f"Reporte Gerencial - {tenant_name}", f"Periodo: {periodo_txt}"])
    ws3["A1"].font = Font(bold=True, size=13)
    ws3["B1"].font = bold_font
    ws3.append([])

    ws3.append(["Indicador Clave (KPI)", "Valor"])
    estilizar_cabecera(ws3, 3)
    tasa_res = f"{round((metricas['solucionados'] / metricas['total_tickets']) * 100)}%" if metricas["total_tickets"] > 0 else "0%"
    for kpi, val in [
        ("Total de Tickets", metricas["total_tickets"]),
        ("Tickets Activos", metricas["activos"]),
        ("Tickets Solucionados", metricas["solucionados"]),
        ("Tasa de Resolución", tasa_res),
        ("Tiempo Promedio de Respuesta (min)", metricas["promedio_respuesta_min"]),
        ("Tiempo Promedio de Solución SLA (min)", metricas["promedio_solucion_min"]),
        ("Satisfacción Promedio (CSAT)", metricas["csat_promedio"]),
        ("Total Encuestas Respondidas", metricas["total_encuestas"]),
    ]:
        ws3.append([kpi, val])

    ws3.append([])
    fila_cat = ws3.max_row + 1
    ws3.append(["Categoría de Soporte", "Total Reportes"])
    for cell in ws3[fila_cat]:
        cell.fill = sub_fill
        cell.font = bold_font
    for c in metricas["por_categoria"]:
        ws3.append([c["name"], c["total"]])

    ws3.append([])
    fila_loc = ws3.max_row + 1
    ws3.append(["Ubicación / Salón", "Falla Principal", "Total Reportes"])
    for cell in ws3[fila_loc]:
        cell.fill = sub_fill
        cell.font = bold_font
    for loc in metricas["por_ubicacion"]:
        ws3.append([loc["location"], loc["falla_principal"], loc["total"]])

    autoajustar_columnas(ws3)

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    sufijo = f"{fecha_inicio or 'historico'}_{fecha_fin or datetime.utcnow().strftime('%Y-%m-%d')}"
    filename = f"Reporte_Zyncro_{sufijo}.xlsx"

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )