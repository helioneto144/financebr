"""POST /api/sync, GET /api/sync/status"""
import asyncio
import logging

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_session
from backend.models import SyncLog
from backend.schemas import SyncLogOut, SyncStatusOut

router = APIRouter(tags=["sync"])
logger = logging.getLogger(__name__)

_sync_running = False


async def _run_sync() -> None:
    global _sync_running
    _sync_running = True
    try:
        from backend.scraper.transactions import sync_all
        await sync_all()
    except Exception as e:
        logger.error(f"Background sync failed: {e}")
    finally:
        _sync_running = False


@router.post("/sync")
async def trigger_sync(background_tasks: BackgroundTasks):
    if _sync_running:
        return {"status": "already_running"}
    background_tasks.add_task(_run_sync)
    return {"status": "started"}


@router.get("/sync/status", response_model=SyncStatusOut)
async def sync_status(session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(SyncLog).order_by(SyncLog.started_at.desc()).limit(1)
    )
    last = result.scalar_one_or_none()
    return SyncStatusOut(
        is_running=_sync_running,
        last_sync=last,
    )


@router.get("/sync/logs", response_model=list[SyncLogOut])
async def sync_logs(session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(SyncLog).order_by(SyncLog.started_at.desc()).limit(20)
    )
    return result.scalars().all()


@router.post("/sync/recategorize")
async def trigger_recategorize():
    """Re-apply all categorization rules and sign corrections to existing transactions.
    Safe to run at any time without a full Pluggy sync.
    """
    from backend.scraper.transactions import recategorize_all

    result = await recategorize_all()
    return {
        "status": "done",
        "categories_updated": result["categories_updated"],
        "amounts_fixed": result["amounts_fixed"],
    }


@router.get("/sync/debug")
async def sync_debug(session: AsyncSession = Depends(get_session)):
    """Returns a diagnostic summary of the current DB state to help identify scraping issues."""
    from sqlalchemy import func

    from backend.models import Account, Transaction

    acc_count = (await session.execute(select(func.count(Account.id)))).scalar_one()
    tx_count = (await session.execute(select(func.count(Transaction.id)))).scalar_one()

    # Accounts with zero balance
    zero_bal_result = await session.execute(
        select(Account.name, Account.institution, Account.account_type, Account.last_synced)
        .where(Account.balance == 0.0)
    )
    zero_balance_accounts = [
        {"name": r.name, "institution": r.institution, "type": r.account_type, "last_synced": str(r.last_synced)}
        for r in zero_bal_result.all()
    ]

    # Category distribution
    cat_dist_result = await session.execute(
        select(Transaction.category_id, func.count(Transaction.id).label("count"))
        .group_by(Transaction.category_id)
        .order_by(func.count(Transaction.id).desc())
    )
    category_distribution = [
        {"category": r.category_id, "count": r.count}
        for r in cat_dist_result.all()
    ]

    return {
        "total_accounts": acc_count,
        "total_transactions": tx_count,
        "zero_balance_accounts": zero_balance_accounts,
        "zero_balance_count": len(zero_balance_accounts),
        "category_distribution": category_distribution,
    }
