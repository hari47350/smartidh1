from apscheduler.schedulers.background import BackgroundScheduler
from storage.mongo_client import db
from health.vital_snapshot_service import generate_vital_snapshot


def start_health_scheduler():
    scheduler = BackgroundScheduler()

    def job():
        users = db.health_records.distinct("user_id")
        for user_id in users:
            generate_vital_snapshot(user_id)

    scheduler.add_job(
        job,
        trigger="interval",
        hours=48   # 🔁 production value
        # minutes=1  # 👈 for testing
    )

    scheduler.start()
