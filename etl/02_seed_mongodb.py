import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

uri = os.environ["MONGODB_URI"]
db_name = os.getenv("MONGODB_DB", "zyncro_nosql")
col_name = os.getenv("MONGODB_COLLECTION", "ticket_events_json")

client = MongoClient(uri)
collection = client[db_name][col_name]

docs = [
    {
        "event_id": "evt-mongo-001",
        "source": "whatsapp_webhook",
        "tenant_id": 1,
        "ticket_id": 1,
        "canal": "whatsapp_cloud_api",
        "metadata": {
            "wa_message_id": "wamid.HBgNNTczMjI3OTAzMTk2FQIAERgSNzEyMzQ1NgA=",
            "device_type": "android",
            "bot_flow": "MENU_PRINCIPAL -> ESPERANDO_UBICACION -> ESPERANDO_TICKET",
        },
        "ingested_at": datetime.now(timezone.utc),
    },
    {
        "event_id": "evt-mongo-002",
        "source": "replica_sync_audit",
        "tenant_id": 1,
        "ticket_id": 9001,
        "canal": "mysql_on_premise",
        "metadata": {
            "sync_node": "sede-bogota-local",
            "tags": ["proyector", "salon-204", "sla-ok"],
        },
        "ingested_at": datetime.now(timezone.utc),
    },
]

for doc in docs:
    collection.update_one(
        {"event_id": doc["event_id"]},
        {"$set": doc},
        upsert=True,
    )

print(f"Documentos listos en {db_name}.{col_name}: {collection.count_documents({})}")