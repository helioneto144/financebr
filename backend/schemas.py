"""Pydantic schemas for API"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel

# ── Account ──────────────────────────────────────────────────────────────────


class AccountOut(BaseModel):
    id: str
    name: str
    institution: str
    account_type: str
    balance: float
    currency: str
    last_synced: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Category ─────────────────────────────────────────────────────────────────


class CategoryOut(BaseModel):
    id: str
    name: str
    icon: str
    color: str
    is_system: bool

    model_config = {"from_attributes": True}


class CategoryCreate(BaseModel):
    id: str
    name: str
    icon: str = "📌"
    color: str = "#9ca3af"


class CategoryBreakdownItem(BaseModel):
    category_id: str
    category_name: str
    icon: str
    color: str
    total: float
    count: int


# ── Transaction ───────────────────────────────────────────────────────────────


class TransactionOut(BaseModel):
    id: str
    account_id: str
    date: str
    description: str
    amount: float
    category_id: Optional[str]
    category: Optional[CategoryOut]
    created_at: datetime

    model_config = {"from_attributes": True}


class TransactionPatch(BaseModel):
    category_id: str


class TransactionSummary(BaseModel):
    period_start: str
    period_end: str
    income: float
    expenses: float
    net: float
    transaction_count: int


class PaginatedTransactions(BaseModel):
    items: list[TransactionOut]
    total: int
    page: int
    page_size: int


class MonthlySummaryItem(BaseModel):
    month: str  # "YYYY-MM"
    income: float
    expenses: float
    net: float


class MerchantTotalItem(BaseModel):
    description: str
    total: float
    count: int


# ── Insights ──────────────────────────────────────────────────────────────────


class InsightOut(BaseModel):
    id: str
    title: str
    body: str
    generated_at: datetime


class InsightsResponse(BaseModel):
    insights: list[InsightOut]
    generated_at: Optional[datetime]


# ── Settings ──────────────────────────────────────────────────────────────────


class SettingsOut(BaseModel):
    email: str
    groq_api_key: str
    sync_interval_minutes: int
    port: int


class SettingsUpdate(BaseModel):
    groq_api_key: Optional[str] = None
    sync_interval_minutes: Optional[int] = None


# ── Sync ─────────────────────────────────────────────────────────────────────


class SyncLogOut(BaseModel):
    id: int
    started_at: datetime
    finished_at: Optional[datetime]
    status: str
    accounts_synced: int
    transactions_added: int
    error_message: Optional[str]

    model_config = {"from_attributes": True}


class SyncStatusOut(BaseModel):
    is_running: bool
    last_sync: Optional[SyncLogOut]
