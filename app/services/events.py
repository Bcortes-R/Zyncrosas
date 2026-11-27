from datetime import datetime
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session


def registrar_evento_ticket(
    db: Session,
    tenant_id: int,
    ticket_id: int,
    event_type: str,
    actor_user_id: Optional[int] = None,
    previous_status: Optional[str] = None,
    new_status: Optional[str] = None,
    details: Optional[str] = None,
) -> None:
    """Inserta un evento en public.ticket_events calculando minutos desde el evento previo."""
    ahora = datetime.utcnow()

    ultimo_evento = db.execute(
        text(
            """
            SELECT created_at
            FROM public.ticket_events
            WHERE ticket_id = :ticket_id
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """
        ),
        {"ticket_id": ticket_id},
    ).fetchone()

    base_dt = ultimo_evento[0] if (ultimo_evento and ultimo_evento[0]) else None
    if not base_dt:
        ticket_row = db.execute(
            text("SELECT created_at FROM public.tickets WHERE id = :ticket_id"),
            {"ticket_id": ticket_id},
        ).fetchone()
        base_dt = ticket_row[0] if (ticket_row and ticket_row[0]) else ahora

    duracion_min = max(0.0, round((ahora - base_dt).total_seconds() / 60.0, 2))

    db.execute(
        text(
            """
            INSERT INTO public.ticket_events (
                tenant_id,
                ticket_id,
                actor_user_id,
                event_type,
                previous_status,
                new_status,
                details,
                duration_from_prev_min,
                created_at
            )
            VALUES (
                :tenant_id,
                :ticket_id,
                :actor_user_id,
                :event_type,
                :previous_status,
                :new_status,
                :details,
                :duration_from_prev_min,
                :created_at
            )
            """
        ),
        {
            "tenant_id": tenant_id,
            "ticket_id": ticket_id,
            "actor_user_id": actor_user_id,
            "event_type": event_type,
            "previous_status": previous_status,
            "new_status": new_status,
            "details": details,
            "duration_from_prev_min": duracion_min,
            "created_at": ahora,
        },
    )