# app/schemas/admin_schemas.py
from pydantic import BaseModel
from typing import Optional

class CategoryCreate(BaseModel):
    name: str
    tenant_id: int

class PriorityCreate(BaseModel):
    agent_id: int
    category_id: int
    prioridad: int
    max_tickets_simultaneos: int = 2

class TicketStatusUpdate(BaseModel):
    status: str # Puede ser: "En proceso", "En espera", "Solucionado"
    motivo_espera: Optional[str] = None
    nota_solucion: Optional[str] = None

class TicketMessageCreate(BaseModel):
    message: str
    sender_name: Optional[str] = "Soporte Técnico"

class AgentCreate(BaseModel):
    name: str
    email: str
    password: str
    tenant_id: int