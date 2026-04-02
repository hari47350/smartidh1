from fastapi import APIRouter, Depends
from auth.auth_middleware import get_current_user
from storage.mongo_client import db

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/vital-snapshot")
def get_vital_snapshot(user=Depends(get_current_user)):
    snapshot = db.health_vital_snapshots.find_one(
        {"user_id": user["_id"]},
        {"_id": 0}
    )

    if not snapshot:
        return {
            "status": "no_snapshot",
            "message": "No vital snapshot available yet"
        }

    return snapshot
