# app/api/dependencies.py
from fastapi import Request, HTTPException, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Tenant

BASE_DOMAIN = "usezyncro.com"

def get_subdomain(request: Request) -> str:
    """Extrae el subdominio de la URL entrante."""
    host = request.headers.get("host", "")
    domain = host.split(":")[0]  # Limpiar el puerto si pruebas en localhost

    # 1. Bypass para entorno de desarrollo (Ngrok o Localhost)
    if "ngrok" in domain or domain in ["127.0.0.1", "localhost"]:
        return "lcb"  # Forzamos el subdominio del colegio para pruebas

    # 2. Lógica para producción (ej: lcb.usezyncro.com)
    if domain.endswith(f".{BASE_DOMAIN}"):
        subdomain = domain.replace(f".{BASE_DOMAIN}", "")
        return subdomain
        
    raise HTTPException(status_code=400, detail="Se requiere un subdominio válido para operar.")

def get_current_tenant(subdomain: str = Depends(get_subdomain), db: Session = Depends(get_db)):
    """Busca la empresa en la BD y la inyecta en las rutas."""
    tenant = db.query(Tenant).filter(Tenant.subdomain == subdomain, Tenant.is_active == True).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Empresa no encontrada o inactiva.")
    return tenant