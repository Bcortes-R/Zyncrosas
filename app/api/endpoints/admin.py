@router.get("/dashboard")
def get_admin_dashboard(db: Session = Depends(get_db)):
    tenant_id_actual = 1 
    
    tickets_activos = db.query(Ticket).filter(Ticket.status.in_(["open", "En proceso", "En espera"])).all()
    categorias = db.query(Category).filter(Category.tenant_id == tenant_id_actual).all()
    agentes = db.query(User).filter(User.tenant_id == tenant_id_actual, User.role == "agent").all()
    
    return {
        "tickets": [
            {
                "id": t.id, 
                "title": t.title, 
                "description": t.description, 
                "status": t.status, 
                "contact_phone": t.contact_phone
            } for t in tickets_activos
        ],
        "categorias": [{"id": c.id, "name": c.name} for c in categorias],
        "agentes": [{"id": a.id, "name": a.name, "email": a.email} for a in agentes]
    }