"""SQLAlchemy async engine, session, and database initialization"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import DB_FILE
from backend.models import Base, Category

DATABASE_URL = f"sqlite+aiosqlite:///{DB_FILE}"

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

SYSTEM_CATEGORIES = [
    {"id": "shopping", "name": "Compras", "icon": "🛍️", "color": "#8b5cf6"},
    {"id": "ecommerce", "name": "E-commerce", "icon": "📦", "color": "#6366f1"},
    {"id": "comida", "name": "Alimentação", "icon": "🍔", "color": "#f59e0b"},
    {"id": "supermercado", "name": "Supermercado", "icon": "🛒", "color": "#10b981"},
    {"id": "transporte", "name": "Transporte", "icon": "🚗", "color": "#3b82f6"},
    {"id": "saude", "name": "Saúde", "icon": "🏥", "color": "#ef4444"},
    {
        "id": "entretenimento",
        "name": "Entretenimento",
        "icon": "🎬",
        "color": "#ec4899",
    },
    {"id": "contas", "name": "Contas e Serviços", "icon": "📄", "color": "#64748b"},
    {"id": "salario", "name": "Salário", "icon": "💼", "color": "#22c55e"},
    {"id": "receita", "name": "Receita", "icon": "💰", "color": "#16a34a"},
    {"id": "transferencia", "name": "Transferência", "icon": "💸", "color": "#14b8a6"},
    {"id": "investimento", "name": "Investimentos", "icon": "📈", "color": "#a855f7"},
    {"id": "outros", "name": "Outros", "icon": "📌", "color": "#9ca3af"},
]


async def get_session() -> AsyncSession:  # type: ignore[return]
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        for cat_data in SYSTEM_CATEGORIES:
            existing = await session.get(Category, cat_data["id"])
            if not existing:
                session.add(
                    Category(
                        id=cat_data["id"],
                        name=cat_data["name"],
                        icon=cat_data["icon"],
                        color=cat_data["color"],
                        is_system=True,
                    )
                )
        await session.commit()
