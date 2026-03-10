"""
FinanceBR Backend Test Suite
Covers: parsing, categorization, API routes, DB models, period logic, edge cases
"""

import json
import os
import sys

# Ensure backend package is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

# ──────────────────────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────────────────────

TEST_DB = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="function")
async def app():
    """Create a fresh FastAPI app backed by an in-memory SQLite DB."""
    from backend import database as db_module
    from backend.database import Base
    from backend.main import app as fastapi_app

    # Patch engine to use in-memory DB
    test_engine = create_async_engine(TEST_DB, echo=False)
    test_session = async_sessionmaker(test_engine, expire_on_commit=False)

    original_engine = db_module.engine
    original_session = db_module.AsyncSessionLocal

    db_module.engine = test_engine
    db_module.AsyncSessionLocal = test_session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed system categories
    async with test_session() as session:
        from backend.database import SYSTEM_CATEGORIES
        from backend.models import Category
        for cat_data in SYSTEM_CATEGORIES:
            session.add(Category(
                id=cat_data["id"], name=cat_data["name"],
                icon=cat_data["icon"], color=cat_data["color"], is_system=True,
            ))
        await session.commit()

    yield fastapi_app

    # Restore
    db_module.engine = original_engine
    db_module.AsyncSessionLocal = original_session
    await test_engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


# ──────────────────────────────────────────────────────────────────────────────
# 1. Parser Tests
# ──────────────────────────────────────────────────────────────────────────────

class TestParseAmount:
    """_parse_amount: Brazilian currency string → float"""

    def setup_method(self):
        from backend.scraper.transactions import _parse_amount
        self.parse = _parse_amount

    def test_positive_brl(self):
        assert self.parse("R$ 1.234,56") == 1234.56

    def test_positive_nbsp(self):
        """Non-breaking space between R$ and value (real Pluggy output)"""
        assert self.parse("R$\xa0250,00") == 250.0

    def test_negative_brl(self):
        assert self.parse("-R$ 99,90") == -99.90

    def test_minus_sign_unicode(self):
        """Pluggy sometimes uses U+2212 (minus sign) instead of hyphen"""
        assert self.parse("−R$ 45,00") == -45.0

    def test_bare_number_comma(self):
        """Bare Brazilian decimal without R$ prefix"""
        assert self.parse("1.234,56") == 1234.56

    def test_integer_value(self):
        assert self.parse("R$ 500,00") == 500.0

    def test_zero(self):
        assert self.parse("R$ 0,00") == 0.0

    def test_empty_string(self):
        assert self.parse("") == 0.0

    def test_whitespace_only(self):
        assert self.parse("   ") == 0.0

    def test_small_cents(self):
        assert self.parse("R$ 0,01") == 0.01

    def test_large_amount(self):
        assert self.parse("R$ 1.000.000,00") == 1_000_000.0

    def test_negative_with_space(self):
        assert self.parse("- R$ 100,00") == -100.0


class TestParseDate:
    """_parse_date: Brazilian date strings → ISO YYYY-MM-DD"""

    def setup_method(self):
        from backend.scraper.transactions import _parse_date
        self.parse = _parse_date

    def test_br_format(self):
        assert self.parse("09/03/2025") == "2025-03-09"

    def test_br_format_single_digits(self):
        assert self.parse("1/3/2025") == "2025-03-01"

    def test_iso_format_passthrough(self):
        assert self.parse("2025-03-09") == "2025-03-09"

    def test_iso_long_passthrough(self):
        """ISO with time component should return just the date"""
        assert self.parse("2025-03-09T15:30:00") == "2025-03-09"

    def test_blank_falls_back_to_today(self):
        from datetime import UTC, datetime
        result = self.parse("")
        today = datetime.now(UTC).date().isoformat()
        assert result == today


class TestMakeId:
    """_make_id: deterministic SHA-256 based ID"""

    def setup_method(self):
        from backend.scraper.transactions import _make_id
        self.make_id = _make_id

    def test_deterministic(self):
        assert self.make_id("a", "b", "c") == self.make_id("a", "b", "c")

    def test_different_inputs_different_ids(self):
        assert self.make_id("nubank", "0") != self.make_id("nubank", "1")

    def test_length_is_24(self):
        assert len(self.make_id("institution", "2025-03-09", "Uber")) == 24

    def test_hex_chars_only(self):
        import re
        result = self.make_id("test", "data")
        assert re.match(r'^[0-9a-f]{24}$', result)


# ──────────────────────────────────────────────────────────────────────────────
# 2. Categorization Tests
# ──────────────────────────────────────────────────────────────────────────────

class TestCategoryRules:
    """categorize_by_rules: regex-based categorization"""

    def setup_method(self):
        from backend.categorizer.rules import categorize_by_rules
        self.cat = categorize_by_rules

    def test_uber(self):
        assert self.cat("Uber * Trip") == "transporte"

    def test_ifood(self):
        assert self.cat("iFood Pedido #12345") == "comida"

    def test_netflix(self):
        assert self.cat("NETFLIX.COM") == "entretenimento"

    def test_spotify(self):
        assert self.cat("Spotify Premium") == "entretenimento"

    def test_amazon(self):
        assert self.cat("Amazon Marketplace") == "ecommerce"

    def test_mercado_livre(self):
        assert self.cat("Mercado Livre Compra") == "ecommerce"

    def test_farmacia(self):
        assert self.cat("Drogasil Farmácia") == "saude"

    def test_supermercado(self):
        assert self.cat("Carrefour Market") == "supermercado"

    def test_pix_transfer(self):
        assert self.cat("Pix Enviado") == "transferencia"

    def test_salary_pt(self):
        assert self.cat("Pagamento Salario Empresa XYZ") == "salario"

    def test_no_match_returns_none(self):
        assert self.cat("Xyzzy Companhia 12345 Aleatório") is None

    def test_case_insensitive(self):
        assert self.cat("UBER") == "transporte"
        assert self.cat("uber") == "transporte"

    def test_academia(self):
        assert self.cat("SmartFit Academia") == "entretenimento"

    def test_posto_gasolina(self):
        assert self.cat("Shell Combustivel") == "transporte"

    def test_hospital(self):
        assert self.cat("Hospital das Clínicas") == "saude"


class TestCategoryOverrides:
    """categorize_by_overrides: high-priority fixes for Pluggy errors"""

    def setup_method(self):
        from backend.categorizer.rules import categorize_by_overrides
        self.cat = categorize_by_overrides

    def test_fatura_cartao(self):
        assert self.cat("Pagamento de Fatura Nubank") == "transferencia"

    def test_pagamento_fatura_variant(self):
        assert self.cat("Pagamento fatura Itau") == "transferencia"

    def test_bank_payment_itau(self):
        """This was broken by the \\| bug — now fixed"""
        assert self.cat("Pagamento Efetuado Itau") == "transferencia"

    def test_bank_payment_bradesco(self):
        assert self.cat("Pagamento Efetuado Bradesco") == "transferencia"

    def test_bank_payment_nubank(self):
        assert self.cat("Pagamento Efetuado Nubank") == "transferencia"

    def test_transferencia_enviada(self):
        """This was also broken by the \\| bug"""
        assert self.cat("Transferência Enviada Santander") == "transferencia"

    def test_estorno_is_receita(self):
        assert self.cat("Estorno Compra iFood") == "receita"

    def test_reembolso(self):
        assert self.cat("Reembolso Benefício") == "receita"

    def test_resgate_investimento(self):
        assert self.cat("Resgate CDB") == "investimento"

    def test_aplicacao_investimento(self):
        assert self.cat("Aplicação Tesouro Direto") == "investimento"

    def test_pagaleve_contas(self):
        assert self.cat("PagaLeve Parcela 1/3") == "contas"

    def test_salary_override(self):
        assert self.cat("Salário Empresa ABC") == "salario"

    def test_no_override_returns_none(self):
        assert self.cat("Compra Mercado Livre") is None


class TestMapCategory:
    """_map_category: full pipeline with Pluggy cat + description + amount"""

    def setup_method(self):
        from backend.scraper.transactions import _map_category
        self.map = _map_category

    def test_pluggy_eating_out(self):
        assert self.map("Eating out", description="Restaurante ABC", amount=-50) == "comida"

    def test_pluggy_groceries(self):
        assert self.map("Groceries", description="Pão de Açúcar", amount=-200) == "supermercado"

    def test_pluggy_transfer_positive_is_receita(self):
        """Generic PIX received → receita"""
        assert self.map("Transfers", description="Transferência Recebida", amount=500) == "receita"

    def test_pluggy_transfer_salary(self):
        assert self.map("Transfer - PIX", description="Pagamento Salario", amount=3000) == "salario"

    def test_pluggy_credit_card_payment_is_transfer(self):
        assert self.map("Credit card payment", description="Pagamento fatura", amount=-1500) == "transferencia"

    def test_description_override_beats_pluggy_cat(self):
        """Even if Pluggy says 'Investments', a fatura pattern overrides"""
        assert self.map("Investments", description="Pagamento de Fatura Itau", amount=-500) == "transferencia"

    def test_unknown_pluggy_cat_falls_to_rules(self):
        assert self.map("Unknown Category", description="Uber Trip", amount=-30) == "transporte"

    def test_unknown_everything_is_outros(self):
        assert self.map("", description="", amount=0) == "outros"

    def test_estorno_overrides_purchase_cat(self):
        assert self.map("Shopping", description="Estorno Compra", amount=100) == "receita"


# ──────────────────────────────────────────────────────────────────────────────
# 3. API Route Tests
# ──────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestAccountsAPI:
    async def test_list_accounts_empty(self, client):
        r = await client.get("/api/accounts")
        assert r.status_code == 200
        assert r.json() == []

    async def test_get_nonexistent_account(self, client):
        r = await client.get("/api/accounts/nonexistent-id")
        assert r.status_code == 404

    async def test_list_accounts_with_data(self, client, app):
        """Insert an account and verify it appears in the list"""
        from backend.database import AsyncSessionLocal
        from backend.models import Account
        from datetime import UTC, datetime as dt

        async with AsyncSessionLocal() as session:
            session.add(Account(
                id="acc-001", name="Nubank CC", institution="Nubank",
                account_type="credit", balance=1500.0, currency="BRL",
                last_synced=dt.now(UTC),
            ))
            await session.commit()

        r = await client.get("/api/accounts")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert data[0]["id"] == "acc-001"
        assert data[0]["balance"] == 1500.0
        assert data[0]["institution"] == "Nubank"


@pytest.mark.asyncio
class TestTransactionsAPI:
    async def _seed(self, additional_accounts=False):
        from backend.database import AsyncSessionLocal
        from backend.models import Account, Transaction
        from datetime import UTC, datetime as dt

        async with AsyncSessionLocal() as session:
            session.add(Account(
                id="acc-001", name="Nubank", institution="Nubank",
                account_type="checking", balance=500.0, currency="BRL",
                last_synced=dt.now(UTC),
            ))
            txs = [
                Transaction(id="tx-001", account_id="acc-001", date="2025-03-01",
                            description="iFood Pedido", amount=-50.0, category_id="comida"),
                Transaction(id="tx-002", account_id="acc-001", date="2025-03-05",
                            description="Salário Empresa", amount=5000.0, category_id="salario"),
                Transaction(id="tx-003", account_id="acc-001", date="2025-02-28",
                            description="Carrefour Market", amount=-200.0, category_id="supermercado"),
                Transaction(id="tx-004", account_id="acc-001", date="2025-03-10",
                            description="Uber Trip", amount=-30.0, category_id="transporte"),
            ]
            for tx in txs:
                session.add(tx)
            await session.commit()

    async def test_list_transactions_empty(self, client):
        r = await client.get("/api/transactions")
        assert r.status_code == 200
        assert r.json()["total"] == 0
        assert r.json()["items"] == []

    async def test_list_transactions_with_data(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 4

    async def test_filter_by_date_from(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions?date_from=2025-03-01")
        assert r.status_code == 200
        assert r.json()["total"] == 3  # Mar 1, Mar 5, Mar 10

    async def test_filter_by_date_to(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions?date_to=2025-02-28")
        assert r.status_code == 200
        assert r.json()["total"] == 1  # Only Feb 28

    async def test_filter_by_date_range(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions?date_from=2025-03-01&date_to=2025-03-05")
        assert r.status_code == 200
        assert r.json()["total"] == 2  # Mar 1 and Mar 5

    async def test_filter_by_category(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions?category_id=comida")
        assert r.status_code == 200
        assert r.json()["total"] == 1
        assert r.json()["items"][0]["description"] == "iFood Pedido"

    async def test_search_description(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions?search=ifood")
        assert r.status_code == 200
        assert r.json()["total"] == 1

    async def test_pagination(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions?page=1&page_size=2")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] == 4
        assert len(data["items"]) == 2
        assert data["page"] == 1
        assert data["page_size"] == 2

    async def test_pagination_page2(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions?page=2&page_size=2")
        assert r.status_code == 200
        data = r.json()
        assert len(data["items"]) == 2

    async def test_pagination_beyond_last_page(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions?page=99&page_size=50")
        assert r.status_code == 200
        assert r.json()["items"] == []

    async def test_summary_basic(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions/summary")
        assert r.status_code == 200
        data = r.json()
        assert data["income"] == 5000.0
        assert data["expenses"] == 280.0  # 50 + 200 + 30
        assert data["net"] == pytest.approx(4720.0)
        assert data["transaction_count"] == 4

    async def test_summary_filtered_by_period(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions/summary?date_from=2025-03-01&date_to=2025-03-31")
        assert r.status_code == 200
        data = r.json()
        assert data["income"] == 5000.0
        assert data["expenses"] == 80.0  # iFood 50 + Uber 30

    async def test_summary_exclude_internal(self, client, app):
        """Transferências should be excluded when exclude_internal=true"""
        from backend.database import AsyncSessionLocal
        from backend.models import Account, Transaction
        from datetime import UTC, datetime as dt

        async with AsyncSessionLocal() as session:
            session.add(Account(
                id="acc-x", name="Test", institution="Test",
                account_type="checking", balance=0.0, currency="BRL",
                last_synced=dt.now(UTC),
            ))
            session.add(Transaction(
                id="tx-t1", account_id="acc-x", date="2025-03-01",
                description="PIX Enviado", amount=-1000.0, category_id="transferencia"
            ))
            session.add(Transaction(
                id="tx-t2", account_id="acc-x", date="2025-03-01",
                description="iFood", amount=-50.0, category_id="comida"
            ))
            await session.commit()

        r = await client.get("/api/transactions/summary?exclude_internal=true")
        assert r.status_code == 200
        assert r.json()["expenses"] == 50.0  # PIX excluded

    async def test_monthly_summary(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions/monthly-summary?date_from=2025-02-01&date_to=2025-03-31")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 2  # Feb and Mar
        months = {d["month"]: d for d in data}
        assert "2025-02" in months
        assert "2025-03" in months
        assert months["2025-02"]["expenses"] == 200.0
        assert months["2025-03"]["income"] == 5000.0

    async def test_top_merchants(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions/top-merchants")
        assert r.status_code == 200
        data = r.json()
        # Should have 3 merchants (carrefour 200, ifood 50, uber 30, salario excluded)
        assert len(data) >= 1
        # Carrefour should be first (highest spend)
        assert data[0]["description"] == "Carrefour Market"
        assert data[0]["total"] == 200.0

    async def test_top_merchants_with_limit(self, client, app):
        await self._seed()
        r = await client.get("/api/transactions/top-merchants?limit=1")
        assert r.status_code == 200
        assert len(r.json()) == 1

    async def test_patch_transaction_category(self, client, app):
        await self._seed()
        r = await client.patch(
            "/api/transactions/tx-001",
            json={"category_id": "entretenimento"},
        )
        assert r.status_code == 200
        assert r.json()["category_id"] == "entretenimento"

    async def test_patch_nonexistent_transaction(self, client, app):
        r = await client.patch(
            "/api/transactions/does-not-exist",
            json={"category_id": "comida"},
        )
        assert r.status_code == 404

    async def test_patch_invalid_category(self, client, app):
        await self._seed()
        r = await client.patch(
            "/api/transactions/tx-001",
            json={"category_id": "categoria-que-nao-existe"},
        )
        assert r.status_code == 400


@pytest.mark.asyncio
class TestCategoriesAPI:
    async def test_list_system_categories(self, client):
        r = await client.get("/api/categories")
        assert r.status_code == 200
        cats = r.json()
        ids = [c["id"] for c in cats]
        # All system categories must be present
        for required in ["comida", "supermercado", "transporte", "saude",
                         "entretenimento", "contas", "salario", "receita",
                         "transferencia", "investimento", "outros", "ecommerce", "shopping"]:
            assert required in ids, f"Missing system category: {required}"

    async def test_create_custom_category(self, client):
        r = await client.post("/api/categories", json={
            "id": "viagem", "name": "Viagem", "icon": "✈️", "color": "#0ea5e9"
        })
        assert r.status_code == 201
        data = r.json()
        assert data["id"] == "viagem"
        assert data["is_system"] is False

    async def test_create_duplicate_category(self, client):
        await client.post("/api/categories", json={
            "id": "minha-cat", "name": "Test", "icon": "📌", "color": "#fff"
        })
        r = await client.post("/api/categories", json={
            "id": "minha-cat", "name": "Test2", "icon": "📌", "color": "#fff"
        })
        assert r.status_code == 409

    async def test_category_breakdown_empty(self, client):
        r = await client.get("/api/categories/breakdown")
        assert r.status_code == 200
        assert r.json() == []

    async def test_category_breakdown_with_data(self, client, app):
        from backend.database import AsyncSessionLocal
        from backend.models import Account, Transaction
        from datetime import UTC, datetime as dt

        async with AsyncSessionLocal() as session:
            session.add(Account(
                id="acc-b", name="Test", institution="Test",
                account_type="checking", balance=0.0, currency="BRL",
                last_synced=dt.now(UTC),
            ))
            for i, (desc, cat, amt) in enumerate([
                ("iFood A", "comida", -50.0),
                ("iFood B", "comida", -30.0),
                ("Uber", "transporte", -25.0),
                ("Salário", "salario", 5000.0),  # should be excluded (positive)
            ]):
                session.add(Transaction(
                    id=f"tx-b{i}", account_id="acc-b", date="2025-03-01",
                    description=desc, amount=amt, category_id=cat
                ))
            await session.commit()

        r = await client.get("/api/categories/breakdown")
        assert r.status_code == 200
        data = r.json()
        # Only expenses (negative amounts)
        cats = {d["category_id"]: d for d in data}
        assert "comida" in cats
        assert "transporte" in cats
        assert "salario" not in cats  # positive → excluded
        assert cats["comida"]["total"] == 80.0
        assert cats["comida"]["count"] == 2


@pytest.mark.asyncio
class TestSyncAPI:
    async def test_sync_status(self, client):
        r = await client.get("/api/sync/status")
        assert r.status_code == 200
        data = r.json()
        assert "is_running" in data

    async def test_sync_logs_empty(self, client):
        r = await client.get("/api/sync/logs")
        assert r.status_code == 200
        assert r.json() == []

    async def test_sync_debug(self, client):
        r = await client.get("/api/sync/debug")
        assert r.status_code == 200
        data = r.json()
        assert "total_accounts" in data
        assert "total_transactions" in data
        assert "zero_balance_count" in data
        assert "zero_balance_accounts" in data
        assert "category_distribution" in data


# ──────────────────────────────────────────────────────────────────────────────
# 4. Edge Cases & Regression Tests
# ──────────────────────────────────────────────────────────────────────────────

class TestParseAmountEdgeCases:
    def setup_method(self):
        from backend.scraper.transactions import _parse_amount
        self.parse = _parse_amount

    def test_handles_garbage_input(self):
        """Should not raise, returns 0"""
        assert self.parse("N/A") == 0.0
        assert self.parse("—") == 0.0
        assert self.parse("...") == 0.0

    def test_amount_with_only_dots(self):
        """Brazilian thousands separator: 1.000 = 1000"""
        assert self.parse("R$ 1.000,00") == 1000.0

    def test_negative_zero(self):
        assert self.parse("-R$ 0,00") == 0.0

    def test_no_cents(self):
        assert self.parse("R$ 100") == 100.0


class TestRegexOverridesBugFix:
    """Specifically tests the \\| → regex alternation bug fix"""

    def setup_method(self):
        from backend.categorizer.rules import categorize_by_overrides
        self.cat = categorize_by_overrides

    def test_pagamento_efetuado_itau_FIXED(self):
        """Was broken: \\| meant literal pipe, never matched"""
        assert self.cat("Pagamento efetuado Itau") == "transferencia"

    def test_pagamento_efetuado_bradesco_FIXED(self):
        assert self.cat("Pagamento efetuado Bradesco") == "transferencia"

    def test_pagamento_efetuado_nubank_FIXED(self):
        assert self.cat("Pagamento efetuado Nubank") == "transferencia"

    def test_pagamento_efetuado_safra_FIXED(self):
        assert self.cat("Pagamento efetuado Safra") == "transferencia"

    def test_transferencia_enviada_santander_FIXED(self):
        assert self.cat("Transferência enviada Santander") == "transferencia"

    def test_transferencia_enviada_bb_FIXED(self):
        assert self.cat("Transferência enviada Banco do Brasil") == "transferencia"


class TestBalanceLabels:
    """BALANCE_LABELS: Portuguese and English label coverage"""

    def test_english_balance_present(self):
        from backend.scraper.transactions import BALANCE_LABELS
        assert "Balance" in BALANCE_LABELS

    def test_portuguese_saldo_present(self):
        from backend.scraper.transactions import BALANCE_LABELS
        assert "Saldo" in BALANCE_LABELS

    def test_saldo_disponivel_present(self):
        from backend.scraper.transactions import BALANCE_LABELS
        assert "Saldo disponível" in BALANCE_LABELS

    def test_saldo_atual_present(self):
        from backend.scraper.transactions import BALANCE_LABELS
        assert "Saldo atual" in BALANCE_LABELS

    def test_all_labels_are_strings(self):
        from backend.scraper.transactions import BALANCE_LABELS
        for label in BALANCE_LABELS:
            assert isinstance(label, str)
            assert len(label) > 0


class TestSummarySQL:
    """Summary endpoint returns correct SQL aggregation, not Python sum"""

    @pytest.mark.asyncio
    async def test_summary_with_no_transactions_returns_zeros(self, client):
        r = await client.get("/api/transactions/summary")
        assert r.status_code == 200
        data = r.json()
        assert data["income"] == 0.0
        assert data["expenses"] == 0.0
        assert data["net"] == 0.0
        assert data["transaction_count"] == 0

    @pytest.mark.asyncio
    async def test_summary_net_is_income_minus_expenses(self, client, app):
        from backend.database import AsyncSessionLocal
        from backend.models import Account, Transaction
        from datetime import UTC, datetime as dt

        async with AsyncSessionLocal() as session:
            session.add(Account(
                id="acc-s", name="Test", institution="Test",
                account_type="checking", balance=0.0, currency="BRL",
                last_synced=dt.now(UTC),
            ))
            session.add(Transaction(
                id="tx-s1", account_id="acc-s", date="2025-03-01",
                description="Salario", amount=3000.0, category_id="salario"
            ))
            session.add(Transaction(
                id="tx-s2", account_id="acc-s", date="2025-03-05",
                description="Supermercado", amount=-500.0, category_id="supermercado"
            ))
            await session.commit()

        r = await client.get("/api/transactions/summary")
        assert r.status_code == 200
        data = r.json()
        assert data["income"] == 3000.0
        assert data["expenses"] == 500.0
        assert data["net"] == pytest.approx(2500.0)
