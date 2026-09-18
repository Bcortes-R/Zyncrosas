# app/schemas/tenant.py
from pydantic import BaseModel

class TenantCreate(BaseModel):
    name: str
    subdomain: str

class TenantResponse(BaseModel):
    id: int
    name: str
    subdomain: str
    is_active: bool

    class Config:
        from_attributes = True # Permite que Pydantic lea los modelos de SQLAlchemy