from datetime import datetime
from storage.mongo_client import db


def generate_vital_snapshot(user_id):
    health_docs = list(
        db.health_records.find({"user_id": user_id})
    )

    if not health_docs:
        return None

    subtype_count = {}

    latest_date = None

    for record in health_docs:
        subtype = record.get("subtype", "unknown")
        subtype_count[subtype] = subtype_count.get(subtype, 0) + 1

        if not latest_date or record["created_at"] > latest_date:
            latest_date = record["created_at"]

    snapshot = {
        "user_id": user_id,
        "generated_at": datetime.utcnow(),
        "summary": {
            "total_health_documents": len(health_docs),
            "documents_by_type": subtype_count,
            "latest_document_date": latest_date
        }
    }

    # Replace old snapshot
    db.health_vital_snapshots.delete_many({"user_id": user_id})
    db.health_vital_snapshots.insert_one(snapshot)

    return snapshot
