import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

import mysql.connector
from dotenv import load_dotenv
from pymongo import MongoClient
from sqlalchemy import create_engine, text

load_dotenv()

ESTADOS_SOLUCIONADOS = {"solucionado", "cerrado", "resuelto", "closed", "resolved"}
ESTADOS_EN_PROGRESO = {"en proceso", "en_proceso", "in_progress", "progreso"}
ESTADOS_EN_ESPERA = {"en espera", "en_espera", "espera", "waiting", "pending"}


def build_escaped_mongo_uri(raw_uri: str) -> str:
    """Escapa usuario y contraseña según RFC 3986 si la URI trae caracteres especiales."""
    limpia = raw_uri.strip()
    match = re.match(r"^(mongodb(?:\+srv)://)([^:]+):([^@]+)@(.+)$", limpia)
    if not match:
        return limpia
    scheme, user, password, rest = match.groups()
    return f"{scheme}{quote_plus(user)}:{quote_plus(password)}@{rest}"


def _normalize_pg_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def _to_utc_naive(dt: Any) -> Optional[datetime]:
    if dt is None:
        return None
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        except ValueError:
            return None
    if isinstance(dt, datetime):
        if dt.tzinfo is not None:
            return dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    return None


def _fmt_colombia(dt_utc: Optional[datetime]) -> Optional[str]:
    if not dt_utc:
        return None
    return (dt_utc - timedelta(hours=5)).strftime("%Y-%m-%d %H:%M")


def _normalizar_estado(raw_status: Optional[str]) -> tuple[str, bool]:
    limpio = (raw_status or "open").strip().lower()
    if limpio in ESTADOS_SOLUCIONADOS:
        return "SOLUCIONADO", True
    if limpio in ESTADOS_EN_PROGRESO:
        return "EN_PROGRESO", False
    if limpio in ESTADOS_EN_ESPERA:
        return "EN_ESPERA", False
    return "ABIERTO", False


def _normalizar_ubicacion(location: Optional[str], description: Optional[str]) -> str:
    loc = (location or "").strip()
    if (not loc or loc.lower() == "no especificada") and description:
        match = re.match(r"^\[([^\]]+)\]", description.strip())
        if match:
            loc = match.group(1).strip()
    if not loc or loc.lower() == "no especificada":
        return "No especificada"
    return loc.title()


def _diff_minutos(inicio: Optional[datetime], fin: Optional[datetime]) -> Optional[float]:
    if not inicio or not fin:
        return None
    mins = round((fin - inicio).total_seconds() / 60.0, 2)
    return max(0.0, mins)


def extract_neon_sql(pg_engine) -> Dict[str, List[Dict[str, Any]]]:
    with pg_engine.connect() as conn:
        tickets = [
            dict(r._mapping)
            for r in conn.execute(
                text(
                    """
                    SELECT id, tenant_id, category_id, assigned_agent_id, title,
                           description, status, contact_phone, location,
                           created_at, started_at, resolved_at
                    FROM public.tickets
                    """
                )
            )
        ]
        categories = {
            r.id: r.name
            for r in conn.execute(text("SELECT id, name FROM public.categories"))
        }
        users = {
            r.id: (r.name or r.email or f"Agente #{r.id}")
            for r in conn.execute(text("SELECT id, name, email FROM public.users"))
        }
        surveys = {
            r.ticket_id: r.rating
            for r in conn.execute(text("SELECT ticket_id, rating FROM public.surveys"))
        }
    return {
        "tickets": tickets,
        "categories": categories,
        "users": users,
        "surveys": surveys,
    }


def extract_mysql_on_premise() -> Dict[str, Any]:
    host = os.getenv("MYSQL_HOST")
    db_name = os.getenv("MYSQL_DB")
    user = os.getenv("MYSQL_USER")
    password = os.getenv("MYSQL_PASSWORD", "")
    port = int(os.getenv("MYSQL_PORT", "3306"))

    if not all([host, db_name, user]):
        return {"tickets": [], "categories": {}, "users": {}}

    conn = mysql.connector.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        database=db_name,
    )
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT id, tenant_id, category_id, assigned_agent_id, title,
                   description, status, contact_phone, location,
                   created_at, started_at, resolved_at
            FROM tickets_replica
            """
        )
        tickets = cursor.fetchall()

        cursor.execute("SELECT id, name FROM categories_replica")
        categories = {row["id"]: row["name"] for row in cursor.fetchall()}

        cursor.execute("SELECT id, name, email FROM users_replica")
        users = {
            row["id"]: (row["name"] or row["email"] or f"Agente Local #{row['id']}")
            for row in cursor.fetchall()
        }
        return {"tickets": tickets, "categories": categories, "users": users}
    finally:
        conn.close()


def extract_mongodb_nosql() -> List[Dict[str, Any]]:
    raw_uri = os.getenv("MONGODB_URI")
    db_name = os.getenv("MONGODB_DB", "zyncro_nosql")
    col_name = os.getenv("MONGODB_COLLECTION", "ticket_events_json")

    if not raw_uri:
        return []

    uri = build_escaped_mongo_uri(raw_uri)
    client = MongoClient(uri)
    try:
        docs = list(client[db_name][col_name].find({}))
        limpios: List[Dict[str, Any]] = []
        for d in docs:
            meta = d.get("metadata") or {}
            limpios.append(
                {
                    "event_id": str(d.get("event_id") or d.get("_id")),
                    "source": d.get("source") or "nosql_event",
                    "tenant_id": d.get("tenant_id"),
                    "ticket_id": d.get("ticket_id"),
                    "canal": d.get("canal") or "mongodb",
                    "wa_message_id": meta.get("wa_message_id"),
                    "ingested_at_utc": _to_utc_naive(d.get("ingested_at")),
                }
            )
        return limpios
    finally:
        client.close()


def transform_records(
    neon_data: Dict[str, Any],
    mysql_data: Dict[str, Any],
    mongo_docs: List[Dict[str, Any]],
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    mongo_by_ticket: Dict[int, Dict[str, Any]] = {}
    for m in mongo_docs:
        tid = m.get("ticket_id")
        if tid is not None and int(tid) not in mongo_by_ticket:
            mongo_by_ticket[int(tid)] = m

    filas_staging: List[Dict[str, Any]] = []
    ahora_utc = datetime.now(timezone.utc).replace(tzinfo=None)

    def _procesar_lote(
        tickets: List[Dict[str, Any]],
        fuente: str,
        prefijo: str,
        cats: Dict[int, str],
        agentes: Dict[int, str],
        ratings_map: Dict[int, int],
    ):
        for t in tickets:
            tid = int(t["id"])
            creado = _to_utc_naive(t.get("created_at"))
            inicio = _to_utc_naive(t.get("started_at"))
            resuelto = _to_utc_naive(t.get("resolved_at"))

            estado_norm, es_cerrado = _normalizar_estado(t.get("status"))
            if es_cerrado and not resuelto:
                resuelto = creado
            if estado_norm == "EN_PROGRESO" and not inicio:
                inicio = creado

            cat_nombre = cats.get(t.get("category_id")) or t.get("title") or "Sin Categoría"
            agente_nombre = (
                agentes.get(t.get("assigned_agent_id"))
                if t.get("assigned_agent_id") is not None
                else "Sin asignar (En cola)"
            )
            rating = ratings_map.get(tid)
            mongo_info = mongo_by_ticket.get(tid)

            filas_staging.append(
                {
                    "ticket_key": f"{prefijo}-{tid}",
                    "fuente_origen": fuente,
                    "ticket_id": tid,
                    "tenant_id": int(t.get("tenant_id") or 1),
                    "categoria": cat_nombre,
                    "agente_nombre": agente_nombre,
                    "ubicacion": _normalizar_ubicacion(t.get("location"), t.get("description")),
                    "estado_original": t.get("status"),
                    "estado_normalizado": estado_norm,
                    "es_cerrado": es_cerrado,
                    "contacto_telefono": t.get("contact_phone"),
                    "fecha_creacion_utc": creado,
                    "fecha_inicio_utc": inicio,
                    "fecha_resolucion_utc": resuelto,
                    "fecha_creacion_col": _fmt_colombia(creado),
                    "fecha_inicio_col": _fmt_colombia(inicio),
                    "fecha_resolucion_col": _fmt_colombia(resuelto),
                    "tiempo_respuesta_min": _diff_minutos(creado, inicio),
                    "tiempo_solucion_min": _diff_minutos(creado, resuelto),
                    "csat_rating": int(rating) if rating is not None else None,
                    "tiene_encuesta": rating is not None,
                    "tiene_evento_nosql": mongo_info is not None,
                    "canal_nosql": mongo_info.get("canal") if mongo_info else None,
                    "cargado_en_utc": ahora_utc,
                }
            )

    _procesar_lote(
        neon_data["tickets"],
        fuente="neon_cloud",
        prefijo="NEON",
        cats=neon_data["categories"],
        agentes=neon_data["users"],
        ratings_map=neon_data["surveys"],
    )
    _procesar_lote(
        mysql_data["tickets"],
        fuente="mysql_on_premise",
        prefijo="MYSQL",
        cats=mysql_data["categories"],
        agentes=mysql_data["users"],
        ratings_map={},
    )

    eventos_cargables: List[Dict[str, Any]] = [
        {**m, "cargado_en_utc": ahora_utc} for m in mongo_docs
    ]

    return filas_staging, eventos_cargables


def load_to_staging(
    pg_engine,
    schema: str,
    filas_tickets: List[Dict[str, Any]],
    filas_nosql: List[Dict[str, Any]],
) -> None:
    with pg_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {schema}.stg_tickets_kpis"))
        conn.execute(text(f"TRUNCATE TABLE {schema}.stg_eventos_nosql"))

        if filas_tickets:
            conn.execute(
                text(
                    f"""
                    INSERT INTO {schema}.stg_tickets_kpis (
                        ticket_key, fuente_origen, ticket_id, tenant_id, categoria,
                        agente_nombre, ubicacion, estado_original, estado_normalizado,
                        es_cerrado, contacto_telefono, fecha_creacion_utc,
                        fecha_inicio_utc, fecha_resolucion_utc, fecha_creacion_col,
                        fecha_inicio_col, fecha_resolucion_col, tiempo_respuesta_min,
                        tiempo_solucion_min, csat_rating, tiene_encuesta,
                        tiene_evento_nosql, canal_nosql, cargado_en_utc
                    ) VALUES (
                        :ticket_key, :fuente_origen, :ticket_id, :tenant_id, :categoria,
                        :agente_nombre, :ubicacion, :estado_original, :estado_normalizado,
                        :es_cerrado, :contacto_telefono, :fecha_creacion_utc,
                        :fecha_inicio_utc, :fecha_resolucion_utc, :fecha_creacion_col,
                        :fecha_inicio_col, :fecha_resolucion_col, :tiempo_respuesta_min,
                        :tiempo_solucion_min, :csat_rating, :tiene_encuesta,
                        :tiene_evento_nosql, :canal_nosql, :cargado_en_utc
                    )
                    """
                ),
                filas_tickets,
            )

        if filas_nosql:
            ahora_utc = datetime.now(timezone.utc).replace(tzinfo=None)
            filas_nosql_limpias = [
                {**row, "cargado_en_utc": row.get("cargado_en_utc") or ahora_utc}
                for row in filas_nosql
            ]
            conn.execute(
                text(
                    f"""
                    INSERT INTO {schema}.stg_eventos_nosql (
                        event_id, source, tenant_id, ticket_id, canal,
                        wa_message_id, ingested_at_utc, cargado_en_utc
                    ) VALUES (
                        :event_id, :source, :tenant_id, :ticket_id, :canal,
                        :wa_message_id, :ingested_at_utc, :cargado_en_utc
                    )
                    """
                ),
                filas_nosql_limpias,
            )


def run() -> None:
    pg_url = _normalize_pg_url(os.environ["DATABASE_URL"])
    staging_schema = os.getenv("STAGING_SCHEMA", "staging")
    pg_engine = create_engine(pg_url, pool_pre_ping=True)

    neon_data = extract_neon_sql(pg_engine)
    mysql_data = extract_mysql_on_premise()
    mongo_docs = extract_mongodb_nosql()

    filas_tickets, filas_nosql = transform_records(neon_data, mysql_data, mongo_docs)
    load_to_staging(pg_engine, staging_schema, filas_tickets, filas_nosql)

    print(
        f"ETL completado -> {staging_schema}.stg_tickets_kpis: {len(filas_tickets)} filas | "
        f"{staging_schema}.stg_eventos_nosql: {len(filas_nosql)} filas"
    )


if __name__ == "__main__":
    run()