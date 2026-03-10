"""GET /api/accounts"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_session
from backend.models import Account
from backend.schemas import AccountOut

router = APIRouter(tags=["accounts"])


@router.get("/accounts", response_model=list[AccountOut])
async def list_accounts(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Account).order_by(Account.name))
    return result.scalars().all()


@router.get("/accounts/{account_id}", response_model=AccountOut)
async def get_account(account_id: str, session: AsyncSession = Depends(get_session)):
    account = await session.get(Account, account_id)
    if not account:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Account not found")
    return account
