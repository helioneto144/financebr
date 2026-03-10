"""APScheduler for periodic sync"""
import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from backend import config as cfg

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None
JOB_ID = "sync_job"


async def _sync_job() -> None:
    try:
        from backend.scraper.transactions import sync_all
        logger.info("Scheduled sync started")
        await sync_all()
        logger.info("Scheduled sync completed")
    except Exception as e:
        logger.error(f"Scheduled sync failed: {e}")


def start_scheduler() -> None:
    global _scheduler
    interval = cfg.get("sync_interval_minutes", 60)
    cookies = cfg.get("cookies", [])

    if not cookies:
        logger.info("No cookies configured; scheduler not started")
        return

    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        _sync_job,
        "interval",
        minutes=interval,
        id=JOB_ID,
        max_instances=1,
        coalesce=True,
    )
    _scheduler.start()
    logger.info(f"Scheduler started with interval={interval}m")


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def reschedule_sync(interval_minutes: int) -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.reschedule_job(JOB_ID, trigger="interval", minutes=interval_minutes)
        logger.info(f"Sync rescheduled to every {interval_minutes} minutes")
