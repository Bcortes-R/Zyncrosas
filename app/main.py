# app/main.py
from fastapi import FastAPI
from app.core.database import engine, Base
from app.api.endpoints import tenants, whatsapp
from app.api.endpoints import whatsapp, admin
from app.api.endpoints import tenants, whatsapp, admin
from app.api.endpoints import whatsapp, admin, tickets

# Esto crea las tablas en PostgreSQL automáticamente
Base.metadata.create_all(bind=engine) 

app = FastAPI(title="Zyncro HelpDesk API")

# Conectamos los routers
app.include_router(tenants.router, prefix="/api/tenants", tags=["Empresas"])
app.include_router(whatsapp.router, prefix="/api/whatsapp", tags=["WhatsApp"])
app.include_router(admin.router, prefix="/api/admin", tags=["Administración"])
app.include_router(tickets.router, prefix="/api/tickets", tags=["Gestión de Tickets"])

@app.get("/")
def read_root():
    return {"mensaje": "¡El motor de Zyncro está funcionando!"}