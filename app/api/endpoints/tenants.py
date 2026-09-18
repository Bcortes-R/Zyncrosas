# app/api/endpoints/tenants.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Tenant
from app.schemas.tenant import TenantCreate, TenantResponse

router = APIRouter()

@router.post("/", response_model=TenantResponse, status_code=201)
def create_tenant(tenant_in: TenantCreate, db: Session = Depends(get_db)):
    # Verificamos que el subdominio no esté repetido
    existe = db.query(Tenant).filter(Tenant.subdomain == tenant_in.subdomain).first()
    if existe:
        raise HTTPException(status_code=400, detail="El subdominio ya existe.")
        
    nuevo_tenant = Tenant(name=tenant_in.name, subdomain=tenant_in.subdomain)
    db.add(nuevo_tenant)
    db.commit()
    db.refresh(nuevo_tenant)
    return nuevo_tenant