"""Run APScheduler with MongoDB-backed leases, checkpoints, and durable execution logs."""

import argparse
import logging
from datetime import timedelta
from threading import Event, Thread

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.config import get_settings
from app.db.mongodb import mongo_manager
from app.modules.automation.tasks import TASKS
from app.modules.collection.repository import now

logger = logging.getLogger("tenderlens.automation")
LEASE_DURATION = timedelta(seconds=120)


class JobLease:
    def __init__(self, db, name, token):
        self.rows = db.automation_state
        self.guard = {"_id": name, "lease_token": token}
        self.stop = Event()
        self.lost = Event()
        self.heartbeat = Thread(target=self._renew, name=f"lease-{name}", daemon=True)

    def _renew(self):
        while not self.stop.wait(20):
            try:
                stamp = now()
                changed = self.rows.update_one({**self.guard, "lease_until": {"$gt": stamp}},
                                               {"$set": {"lease_until": stamp + LEASE_DURATION}})
                if changed.matched_count:
                    continue
            except PyMongoError:
                logger.warning("Unable to renew automation lease")
            self.lost.set()
            return

    def active(self):
        return not self.lost.is_set() and not self.stop.is_set()

    def cursor(self):
        return (self.rows.find_one(self.guard, {"cursor": 1}) or {}).get("cursor")

    def checkpoint(self, value):
        if self.active():
            self.rows.update_one(self.guard, {"$set": {"cursor": value}})


def run_task(db, settings, name):
    task = TASKS[name]
    stamp, token = now(), ObjectId()
    try:
        previous = db.automation_state.find_one_and_update(
            {"_id": name, "$or": [{"lease_until": {"$exists": False}}, {"lease_until": {"$lte": stamp}}]},
            {"$set": {"lease_token": token, "lease_until": stamp + LEASE_DURATION, "active_run": token}},
            upsert=True, return_document=ReturnDocument.BEFORE,
        )
    except DuplicateKeyError:
        return None
    lease = JobLease(db, name, token)
    counts = {}
    status, error = "failed", None
    try:
        if previous and previous.get("active_run"):
            db.automation_runs.update_one({"_id": previous["active_run"], "status": "running"},
                                          {"$set": {"status": "abandoned", "finished_at": stamp, "updated_at": stamp}})
        db.automation_runs.insert_one({"_id": token, "job": name, "started_at": stamp, "created_at": stamp,
                                       "updated_at": stamp, "status": "running"})
        lease.heartbeat.start()
        counts = task(db, settings, lease)
        status = "abandoned" if lease.lost.is_set() else (
            "partial" if counts.get("failed") else "succeeded"
        )
    except Exception as exc:
        error = type(exc).__name__
        logger.error("Automation job %s failed (%s)", name, error)
    finally:
        lease.stop.set()
        if lease.heartbeat.ident is not None:
            lease.heartbeat.join()
        finish = now()
        try:
            db.automation_runs.update_one(
                {"_id": token, "status": "running"},
                {"$set": {"status": status, "updated_at": finish, "finished_at": finish,
                          "counts": counts, **({"error": error} if error else {})}},
            )
        finally:
            db.automation_state.update_one(lease.guard, {
                "$unset": {"lease_token": "", "lease_until": "", "active_run": ""},
            })
    return db.automation_runs.find_one({"_id": token})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", choices=TASKS, help="Run one job and exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    db = mongo_manager.connect()
    scheduler = None
    try:
        if args.once:
            result = run_task(db, settings, args.once)
            return int(result is not None and result["status"] != "succeeded")
        from apscheduler.schedulers.blocking import BlockingScheduler

        scheduler = BlockingScheduler(timezone="UTC")
        for name in TASKS:
            interval = getattr(settings, f"SCHEDULE_{name.upper()}_MINUTES")
            if interval:
                scheduler.add_job(run_task, "interval", minutes=interval, args=[db, settings, name],
                                  id=name, coalesce=True, max_instances=1,
                                  misfire_grace_time=60, next_run_time=now())
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        return 0
    finally:
        if scheduler is not None and scheduler.running:
            scheduler.shutdown(wait=True)
        mongo_manager.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
