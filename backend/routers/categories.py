"""GET /api/categories, breakdown, POST"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_session
from backend.models import Category, Transaction
from backend.schemas import CategoryBreakdownItem, CategoryCreate, CategoryOut

router = APIRouter(tags=["categories"])


@router.get("/categories", response_model=list[CategoryOut])
async def list_categories(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Category).order_by(Category.name))
    return result.scalars().all()


@router.post("/categories", response_model=CategoryOut, status_code=201)
async def create_category(
    body: CategoryCreate, session: AsyncSession = Depends(get_session)
):
    existing = await session.get(Category, body.id)
    if existing:
        raise HTTPException(status_code=409, detail="Category already exists")
    cat = Category(
        id=body.id,
        name=body.name,
        icon=body.icon,
        color=body.color,
        is_system=False,
    )
    session.add(cat)
    await session.commit()
    await session.refresh(cat)
    return cat


@router.get("/categories/breakdown", response_model=list[CategoryBreakdownItem])
async def category_breakdown(
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    account_id: Optional[str] = Query(None),
    exclude_internal: bool = Query(False),
    session: AsyncSession = Depends(get_session),
):
    # Build ALL conditions before GROUP BY to ensure proper WHERE (not HAVING) clauses.
    conditions = [Transaction.amount < 0]  # expenses only
    if account_id:
        conditions.append(Transaction.account_id == account_id)
    if date_from:
        conditions.append(Transaction.date >= date_from)
    if date_to:
        conditions.append(Transaction.date <= date_to)
    if exclude_internal:
        conditions.append(Transaction.category_id != "transferencia")

    q = (
        select(
            Category.id,
            Category.name,
            Category.icon,
            Category.color,
            func.sum(Transaction.amount).label("total"),
            func.count(Transaction.id).label("count"),
        )
        .join(Transaction, Transaction.category_id == Category.id)
        .where(*conditions)
        .group_by(Category.id)
        .order_by(func.sum(Transaction.amount).asc())
    )

    result = await session.execute(q)
    rows = result.all()

    return [
        CategoryBreakdownItem(
            category_id=row.id,
            category_name=row.name,
            icon=row.icon,
            color=row.color,
            total=abs(row.total),
            count=row.count,
        )
        for row in rows
    ]
