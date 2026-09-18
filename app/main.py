import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.database import engine, Base
from app.api.endpoints import tenants, whatsapp, admin, tickets

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Zyncro HelpDesk API")

# 1. Permisos para que React pueda comunicarse con FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Conectamos los módulos del Backend
app.include_router(tenants.router, prefix="/api/tenants", tags=["Empresas"])
app.include_router(whatsapp.router, prefix="/api/whatsapp", tags=["WhatsApp"])
app.include_router(admin.router, prefix="/api/admin", tags=["Administración"])
app.include_router(tickets.router, prefix="/api/tickets", tags=["Gestión de Tickets"])

# 3. Montamos el Frontend de React en la raíz del dominio
# FastAPI buscará la carpeta "dist" que genera React al compilarse
frontend_path = os.path.join(os.getcwd(), "frontend", "dist")
if os.path.isdir(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
else:
    @app.get("/")
    def read_root():
        return {"mensaje": "API funcionando. Frontend de React aún no compilado."}