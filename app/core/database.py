# app/core/database.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.core.config import settings

# Creamos el motor de conexión
engine = create_engine(settings.DATABASE_URL)

# Configuramos la sesión
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Clase base para tus modelos
Base = declarative_base()

def get_db():
    """Dependencia para inyectar la sesión de BD en las rutas"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()