# app/api/endpoints/admin.py
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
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
    # Verificamos si el correo ya existe
    if db.query(User).filter(User.email == agent_in.email).first():
        raise HTTPException(status_code=400, detail="El correo ya está registrado")
        
    nuevo_agente = User(
        name=agent_in.name,
        email=agent_in.email,
        hashed_password=agent_in.password, # Para el MVP lo guardamos directo
        role="agent",
        tenant_id=agent_in.tenant_id
    )
    db.add(nuevo_agente)
    db.commit()
    return {"mensaje": "Agente creado exitosamente"}

@router.post("/priorities")
def assign_priority(prio_in: PriorityCreate, db: Session = Depends(get_db)):
    # Verificamos si el agente ya tiene esa categoría asignada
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

@router.get("/dashboard", response_class=HTMLResponse)
def get_admin_dashboard(db: Session = Depends(get_db)):
    tenant_id_actual = 1 # Hardcoded temporalmente para el MVP del Liceo
    
    # Consultas para los menús desplegables
    categorias = db.query(Category).filter(Category.tenant_id == tenant_id_actual).all()
    agentes = db.query(User).filter(User.tenant_id == tenant_id_actual, User.role == "agent").all()
    
    cat_options = "".join([f"<option value='{c.id}'>{c.name}</option>" for c in categorias])
    agent_options = "".join([f"<option value='{a.id}'>{a.name} ({a.email})</option>" for a in agentes])

    html_content = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <title>Zyncro Admin | Configuración</title>
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, sans-serif; background-color: #f4f7f6; margin: 0; display: flex; }}
            .sidebar {{ height: 100vh; width: 250px; background-color: #2c3e50; color: white; padding-top: 20px; position: fixed; }}
            .sidebar h2 {{ text-align: center; color: #e67e22; }}
            .sidebar a {{ color: white; text-decoration: none; display: block; padding: 15px 20px; border-bottom: 1px solid #34495e; }}
            .sidebar a:hover {{ background-color: #e67e22; }}
            .content {{ margin-left: 250px; padding: 40px; width: 100%; }}
            .card {{ background: white; padding: 25px; border-radius: 8px; box-shadow: 0 4px 8px rgba(0,0,0,0.1); margin-bottom: 30px; }}
            h3 {{ color: #2c3e50; margin-top: 0; border-bottom: 2px solid #e67e22; padding-bottom: 10px; display: inline-block; }}
            .form-group {{ margin-bottom: 15px; }}
            label {{ display: block; margin-bottom: 5px; font-weight: bold; color: #555; }}
            input, select {{ width: 100%; padding: 10px; border: 1px solid #ccc; border-radius: 4px; box-sizing: border-box; }}
            button {{ background-color: #e67e22; color: white; border: none; padding: 10px 20px; border-radius: 4px; cursor: pointer; font-weight: bold; width: 100%; }}
            button:hover {{ background-color: #d67118; }}
        </style>
    </head>
    <body>
        <div class="sidebar">
            <h2>🦊 Zyncro</h2>
            <a href="#">⚙️ Configuración (Admin)</a>
        </div>
        <div class="content">
            <h1 style="color: #333;">Panel de Configuración</h1>
            
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
                <!-- Formulario Crear Categoría -->
                <div class="card">
                    <h3>📁 Nueva Categoría</h3>
                    <div class="form-group">
                        <label>Nombre de la Categoría</label>
                        <input type="text" id="cat_name" placeholder="Ej: Mantenimiento Preventivo">
                    </div>
                    <button onclick="crearCategoria()">Crear Categoría</button>
                </div>

                <!-- Formulario Crear Agente -->
                <div class="card">
                    <h3>👨‍💻 Nuevo Agente</h3>
                    <div class="form-group">
                        <label>Nombre Completo</label>
                        <input type="text" id="agent_name" placeholder="Ej: Carlos TI">
                    </div>
                    <div class="form-group">
                        <label>Correo Electrónico</label>
                        <input type="email" id="agent_email" placeholder="carlos@liceodecolombia.edu.co">
                    </div>
                    <div class="form-group">
                        <label>Contraseña Temporal</label>
                        <input type="password" id="agent_password" placeholder="********">
                    </div>
                    <button onclick="crearAgente()">Registrar Agente</button>
                </div>
            </div>

            <!-- Formulario Asignar Prioridad -->
            <div class="card">
                <h3>⚖️ Asignar Reglas de Prioridad</h3>
                <div style="display: grid; grid-template-columns: 1fr 1fr 1fr 1fr; gap: 15px;">
                    <div class="form-group">
                        <label>Seleccionar Agente</label>
                        <select id="prio_agent">{agent_options}</select>
                    </div>
                    <div class="form-group">
                        <label>Seleccionar Categoría</label>
                        <select id="prio_cat">{cat_options}</select>
                    </div>
                    <div class="form-group">
                        <label>Nivel de Prioridad (1 es mejor)</label>
                        <input type="number" id="prio_nivel" value="1" min="1" max="5">
                    </div>
                    <div class="form-group">
                        <label>Límite de Tickets</label>
                        <input type="number" id="prio_limit" value="2" min="1">
                    </div>
                </div>
                <button onclick="asignarPrioridad()" style="margin-top: 10px;">Vincular Agente y Categoría</button>
            </div>
        </div>

        <script>
            const tenant_id = 1;

            async function crearCategoria() {{
                const name = document.getElementById('cat_name').value;
                if(!name) return alert('Ingrese un nombre');
                
                const res = await fetch('/api/admin/categories', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{name, tenant_id}})
                }});
                alert(await res.json().then(d => d.mensaje || d.detail));
                location.reload();
            }}

            async function crearAgente() {{
                const name = document.getElementById('agent_name').value;
                const email = document.getElementById('agent_email').value;
                const password = document.getElementById('agent_password').value;
                
                if(!name || !email || !password) return alert('Complete todos los campos');
                
                const res = await fetch('/api/admin/agents', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{name, email, password, tenant_id}})
                }});
                alert(await res.json().then(d => d.mensaje || d.detail));
                location.reload();
            }}

            async function asignarPrioridad() {{
                const agent_id = parseInt(document.getElementById('prio_agent').value);
                const category_id = parseInt(document.getElementById('prio_cat').value);
                const prioridad = parseInt(document.getElementById('prio_nivel').value);
                const max_tickets_simultaneos = parseInt(document.getElementById('prio_limit').value);
                
                if(!agent_id || !category_id) return alert('Debe haber agentes y categorías creadas');

                const res = await fetch('/api/admin/priorities', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{agent_id, category_id, prioridad, max_tickets_simultaneos}})
                }});
                alert(await res.json().then(d => d.mensaje || d.detail));
            }}
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content, status_code=200)