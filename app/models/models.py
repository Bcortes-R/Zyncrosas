from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import declarative_base, relationship

# ¡ATENCIÓN! Cambia la contraseña por la que definiste en Docker
DATABASE_URL = "postgresql://zyncro_admin:Ruben1407****@db:5432/zyncro_saas"

engine = create_engine(DATABASE_URL, echo=True)
Base = declarative_base()

class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), index=True)
    subdomain = Column(String(50), unique=True, index=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    users = relationship("User", back_populates="tenant")
    tickets = relationship("Ticket", back_populates="tenant")
    categories = relationship("Category", back_populates="tenant")
    bot_menus = relationship("BotMenu", back_populates="tenant")
    primary_color = Column(String(20), default="#f97316")

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey('tenants.id'), nullable=False, index=True)
    name = Column(String(100), nullable=True)
    email = Column(String(150), nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), default="client") 
    
    tenant = relationship("Tenant", back_populates="users")
    agent_priorities = relationship("AgentCategoryPriority", back_populates="agent")
    assigned_tickets = relationship("Ticket", back_populates="assigned_agent")
    is_active = Column(Boolean, default=True)

class Category(Base):
    __tablename__ = 'categories'
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey('tenants.id'), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    
    tenant = relationship("Tenant", back_populates="categories")
    tickets = relationship("Ticket", back_populates="category")
    agent_priorities = relationship("AgentCategoryPriority", back_populates="category")

class AgentCategoryPriority(Base):
    __tablename__ = 'agent_category_priority'
    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    category_id = Column(Integer, ForeignKey('categories.id'), nullable=False, index=True)
    prioridad = Column(Integer, nullable=False) # 1 (Alta), 2 (Media), 3 (Baja)
    max_tickets_simultaneos = Column(Integer, default=2)
    
    agent = relationship("User", back_populates="agent_priorities")
    category = relationship("Category", back_populates="agent_priorities")

class Ticket(Base):
    __tablename__ = 'tickets'
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey('tenants.id'), nullable=False, index=True)
    category_id = Column(Integer, ForeignKey('categories.id'), nullable=True, index=True)
    assigned_agent_id = Column(Integer, ForeignKey('users.id'), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(String, nullable=False)
    contact_phone = Column(String(50), nullable=True)
    status = Column(String(50), default="open") 
    created_at = Column(DateTime, default=datetime.utcnow)
    
    tenant = relationship("Tenant", back_populates="tickets")
    category = relationship("Category", back_populates="tickets")
    assigned_agent = relationship("User", back_populates="assigned_tickets")
    survey = relationship("Survey", back_populates="ticket", uselist=False)
    location = Column(String(150), default="No especificada")
    started_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    resolution_note = Column(Text, nullable=True)
    agent_messages = Column(Text, nullable=True)

# --- NUEVAS TABLAS PARA EL SAAS MULTI-TENANT ---

class BotMenu(Base):
    __tablename__ = 'bot_menus'
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey('tenants.id'), nullable=False, index=True)
    option_number = Column(String(10), nullable=False) # Ej: "1", "2"
    option_title = Column(String(100), nullable=False) # Ej: "Soporte Phidias"
    response_text = Column(Text, nullable=False) # El texto que responde el bot
    category_id = Column(Integer, ForeignKey('categories.id'), nullable=True) # A qué categoría enlaza
    
    tenant = relationship("Tenant", back_populates="bot_menus")
    category = relationship("Category")

class Survey(Base):
    __tablename__ = 'surveys'
    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(Integer, ForeignKey('tickets.id'), nullable=False, unique=True)
    rating = Column(Integer, nullable=False) # 1 al 5
    comments = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    ticket = relationship("Ticket", back_populates="survey")

if __name__ == "__main__":
    print("Creando tablas en la base de datos...")
    Base.metadata.create_all(bind=engine)
    print("¡Tablas creadas exitosamente!")