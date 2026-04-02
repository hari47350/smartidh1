# from fastapi import APIRouter, Depends
# from datetime import datetime, timedelta
# from auth.auth_middleware import get_current_user
# from storage.mongo_client import db

# router = APIRouter(
#     prefix="/health",
#     tags=["Health"]
# )

# @router.get("")
# def get_health_records(
#     type: str = "all",   # all | recent | upcoming
#     user=Depends(get_current_user)
# ):
#     query = {"user_id": user["_id"]}

#     now = datetime.utcnow()

#     # -------------------------
#     # RECENT: last 30 days
#     # -------------------------
#     if type == "recent":
#         since = now - timedelta(days=30)
#         query["created_at"] = {"$gte": since}

#     # -------------------------
#     # UPCOMING: future events
#     # -------------------------
#     if type == "upcoming":
#         query["next_due_date"] = {"$gte": now}

#     records = list(
#         db.health_records.find(query).sort("created_at", -1)
#     )

#     results = []

#     for record in records:
#         raw_doc = db.raw_documents.find_one(
#             {"_id": record["raw_document_id"]}
#         )

#         if not raw_doc:
#             continue

#         results.append({
#             "health_record_id": str(record["_id"]),
#             "document_id": str(raw_doc["_id"]),
#             "filename": raw_doc["original_filename"],
#             "uploaded_at": raw_doc["uploaded_at"],
#             "next_due_date": record.get("next_due_date"),
#             "file_url": raw_doc["file_url"]
#         })

#     return {
#         "type": type,
#         "count": len(results),
#         "records": results
#     }

from fastapi import APIRouter, Depends
from auth.auth_middleware import get_current_user
from storage.mongo_client import db

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
def get_health_docs(user=Depends(get_current_user)):
    docs = db.documents.find({
        "user_id": user["_id"],
        "document_type": "health_report"
    })

    results = []
    for doc in docs:
        record = db.health_records.find_one(
            {"document_id": doc["_id"]},
            {"_id": 0}
        )

        if record:
            if "document_id" in record:
                record["document_id"] = str(record["document_id"])
            if "user_id" in record:
                record["user_id"] = str(record["user_id"])

            results.append(record)

    return {
        "count": len(results),
        "records": results
    }
