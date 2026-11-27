import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import app.models.models  # noqa: F401
from app.api.endpoints import admin, tenants, tickets, whatsapp
from app.core.config import settings
from app.core.database import Base, engine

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

# 2. Conectamos los módulos del Backend (Tienen prioridad)
app.include_router(tenants.router, prefix="/api/tenants", tags=["Empresas"])
app.include_router(whatsapp.router, prefix="/api/whatsapp", tags=["WhatsApp"])
app.include_router(admin.router, prefix="/api/admin", tags=["Administración"])
app.include_router(tickets.router, prefix="/api/tickets", tags=["Gestión de Tickets"])

# 3. Manejo Inteligente del Frontend y React Router (SPA)
frontend_path = os.path.join(os.getcwd(), "frontend", "dist")

if os.path.isdir(frontend_path):
    # A. Servimos la carpeta "assets" directamente (donde Vite guarda el CSS y JS)
    assets_path = os.path.join(frontend_path, "assets")
    if os.path.isdir(assets_path):
        app.mount("/assets", StaticFiles(directory=assets_path), name="assets")

    # B. Catch-all: Atrapa cualquier otra ruta (ej: /config, /agentes)
    @app.get("/{catchall:path}")
    def serve_react_app(catchall: str):
        file_path = os.path.join(frontend_path, catchall)
        
        # Si piden un archivo estático real en la raíz (ej: favicon.ico, vite.svg)
        if os.path.isfile(file_path):
            return FileResponse(file_path)
        
        # Si piden una ruta de React (no es un archivo real), devolvemos index.html
        index_path = os.path.join(frontend_path, "index.html")
        if os.path.isfile(index_path):
            return FileResponse(index_path)
            
        return {"error": "Frontend no encontrado. Compila React primero."}
else:
    @app.get("/")
    def read_root():
        return {"mensaje": "API funcionando. Frontend de React aún no compilado."}