from collections import defaultdict  # kept for potential future use
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.database import get_session
from backend.models import Category, Transaction
from backend.schemas import (
    MerchantTotalItem,
    MonthlySummaryItem,
    PaginatedTransactions,
    TransactionOut,
    TransactionPatch,
    TransactionSummary,
)

router = APIRouter(tags=["transactions"])


@router.get("/transactions", response_model=PaginatedTransactions)
async def list_transactions(
    account_id: Optional[str] = Query(None),
    category_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
):
    q = (
        select(Transaction)
        .options(selectinload(Transaction.category))
        .order_by(Transaction.date.desc(), Transaction.created_at.desc())
    )

    if account_id:
        q = q.where(Transaction.account_id == account_id)
    if category_id:
        q = q.where(Transaction.category_id == category_id)
    if search:
        q = q.where(Transaction.description.ilike(f"%{search}%"))
    if date_from:
        q = q.where(Transaction.date >= date_from)
    if date_to:
        q = q.where(Transaction.date <= date_to)

    # Count
    count_q = select(func.count()).select_from(q.subquery())
    total = (await session.execute(count_q)).scalar_one()

    # Paginate
    q = q.offset((page - 1) * page_size).limit(page_size)
    items = (await session.execute(q)).scalars().all()

    return PaginatedTransactions(
        items=items, total=total, page=page, page_size=page_size
    )


@router.get("/transactions/summary", response_model=TransactionSummary)
async def get_summary(
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    account_id: Optional[str] = Query(None),
    exclude_internal: bool = Query(False),
    session: AsyncSession = Depends(get_session),
):
    """Aggregates income/expenses in SQL — no in-memory row loading."""
    income_expr = func.coalesce(
        func.sum(case((Transaction.amount > 0, Transaction.amount), else_=0)), 0.0
    ).label("income")
    expense_expr = func.coalesce(
        func.sum(case((Transaction.amount < 0, Transaction.amount), else_=0)), 0.0
    ).label("expenses_raw")
    count_expr = func.count(Transaction.id).label("total_count")

    q = select(income_expr, expense_expr, count_expr)
    if account_id:
        q = q.where(Transaction.account_id == account_id)
    if date_from:
        q = q.where(Transaction.date >= date_from)
    if date_to:
        q = q.where(Transaction.date <= date_to)
    if exclude_internal:
        q = q.where(Transaction.category_id != "transferencia")

    row = (await session.execute(q)).one()
    income = float(row.income or 0)
    expenses_raw = float(row.expenses_raw or 0)

    return TransactionSummary(
        period_start=date_from or "",
        period_end=date_to or "",
        income=income,
        expenses=abs(expenses_raw),
        net=income + expenses_raw,
        transaction_count=row.total_count,
    )


@router.get("/transactions/monthly-summary", response_model=list[MonthlySummaryItem])
async def monthly_summary(
    date_from: str = Query(...),
    date_to: str = Query(...),
    account_id: Optional[str] = Query(None),
    exclude_internal: bool = Query(False),
    session: AsyncSession = Depends(get_session),
):
    """Returns income and expenses grouped by YYYY-MM month using SQL aggregation."""
    month_col = func.substr(Transaction.date, 1, 7).label("month")
    income_expr = func.coalesce(
        func.sum(case((Transaction.amount > 0, Transaction.amount), else_=0)), 0.0
    ).label("income")
    expense_expr = func.coalesce(
        func.sum(case((Transaction.amount < 0, Transaction.amount), else_=0)), 0.0
    ).label("expenses_raw")

    q = (
        select(month_col, income_expr, expense_expr)
        .where(
            Transaction.date >= date_from,
            Transaction.date <= date_to,
        )
        .group_by(month_col)
        .order_by(month_col)
    )
    if account_id:
        q = q.where(Transaction.account_id == account_id)
    if exclude_internal:
        q = q.where(Transaction.category_id != "transferencia")

    result = await session.execute(q)
    rows = result.all()

    return [
        MonthlySummaryItem(
            month=row.month,
            income=float(row.income),
            expenses=abs(float(row.expenses_raw)),
            net=float(row.income) + float(row.expenses_raw),
        )
        for row in rows
    ]


@router.get("/transactions/top-merchants", response_model=list[MerchantTotalItem])
async def top_merchants(
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    account_id: Optional[str] = Query(None),
    exclude_internal: bool = Query(True),
    limit: int = Query(10, ge=1, le=50),
    session: AsyncSession = Depends(get_session),
):
    """Returns top spending payees grouped by description (expenses only) via SQL aggregation."""
    # Build ALL WHERE conditions BEFORE .limit() — appending after limit
    # causes SQLAlchemy to emit them as post-LIMIT conditions in SQLite which
    # silently ignores date/account filters.
    conditions = [Transaction.amount < 0]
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
            Transaction.description,
            func.sum(func.abs(Transaction.amount)).label("total"),
            func.count(Transaction.id).label("count"),
        )
        .where(*conditions)
        .group_by(Transaction.description)
        .order_by(func.sum(func.abs(Transaction.amount)).desc())
        .limit(limit)
    )

    result = await session.execute(q)
    rows = result.all()

    return [
        MerchantTotalItem(
            description=row.description,
            total=float(row.total),
            count=row.count,
        )
        for row in rows
    ]


@router.get("/accounts/{account_id}/transactions", response_model=PaginatedTransactions)
async def account_transactions(
    account_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
):
    q = (
        select(Transaction)
        .options(selectinload(Transaction.category))
        .where(Transaction.account_id == account_id)
        .order_by(Transaction.date.desc())
    )

    count_q = select(func.count()).select_from(q.subquery())
    total = (await session.execute(count_q)).scalar_one()

    q = q.offset((page - 1) * page_size).limit(page_size)
    items = (await session.execute(q)).scalars().all()

    return PaginatedTransactions(
        items=items, total=total, page=page, page_size=page_size
    )


@router.patch("/transactions/{transaction_id}", response_model=TransactionOut)
async def update_transaction(
    transaction_id: str,
    patch: TransactionPatch,
    session: AsyncSession = Depends(get_session),
):
    tx = await session.get(
        Transaction, transaction_id, options=[selectinload(Transaction.category)]
    )
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    # Validate category
    cat = await session.get(Category, patch.category_id)
    if not cat:
        raise HTTPException(status_code=400, detail="Category not found")

    tx.category_id = patch.category_id
    await session.commit()
    await session.refresh(tx)
    return tx
