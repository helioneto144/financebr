"""Extract accounts and transactions from meu.pluggy.ai via Playwright"""

import hashlib
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any, Optional

from backend import config as cfg

logger = logging.getLogger(__name__)

BASE_URL = "https://meu.pluggy.ai"
ACCOUNT_URL = f"{BASE_URL}/account"

# Labels that indicate a balance field in the Pluggy UI (Portuguese + English)
BALANCE_LABELS: frozenset[str] = frozenset({
    "Balance",
    "Saldo",
    "Saldo disponível",
    "Saldo atual",
    "Saldo em conta",
    "Available balance",
    "Current balance",
})

# Storage for API-intercepted data during scraping
_api_intercepted_accounts: list[dict[str, Any]] = []
_api_intercepted_items: list[dict[str, Any]] = []

# Map Pluggy English categories → our category IDs
PLUGGY_CATEGORY_MAP: dict[str, str] = {
    # Transferências internas (não contam como despesa real)
    "transfers": "transferencia",
    "transfer - internal": "transferencia",
    "credit card payment": "transferencia",
    "same person transfer": "transferencia",
    "transfer - pix": "transferencia",
    # Comida
    "eating out": "comida",
    "food": "comida",
    "restaurant": "comida",
    "food delivery": "comida",
    "food and drinks": "comida",
    # Supermercado
    "groceries": "supermercado",
    "supermarket": "supermercado",
    # Transporte
    "travel": "transporte",
    "transport": "transporte",
    "car": "transporte",
    "fuel": "transporte",
    "gas stations": "transporte",
    "vehicle maintenance": "transporte",
    "parking": "transporte",
    "transportation": "transporte",
    "taxi and ride-hailing": "transporte",
    "tolls and in vehicle payment": "transporte",
    "bicycle": "transporte",
    "airport and airlines": "transporte",
    "automotive": "transporte",
    "accomodation": "transporte",
    # Shopping / Compras
    "shopping": "shopping",
    "clothing": "shopping",
    "electronics": "shopping",
    "houseware": "shopping",
    "kids and toys": "shopping",
    "sports goods": "shopping",
    "office supplies": "shopping",
    "online shopping": "ecommerce",
    # Saúde
    "health and beauty": "saude",
    "health": "saude",
    "pharmacy": "saude",
    "healthcare": "saude",
    "optometry": "saude",
    "pet supplies and vet": "saude",
    # Contas / Serviços
    "services": "contas",
    "loans and financing": "contas",
    "taxes": "contas",
    "education": "contas",
    "home": "contas",
    "bank fees": "contas",
    "credit card": "contas",
    "telecommunications": "contas",
    "internet": "contas",
    "insurance": "contas",
    "rent": "contas",
    "tax on financial operations": "contas",
    "interests charged": "contas",
    "late payment and overdraft costs": "contas",
    "loans": "contas",
    "school": "contas",
    "university": "contas",
    # Entretenimento
    "sports practice": "entretenimento",
    "entertainment": "entretenimento",
    "leisure": "entretenimento",
    "digital services": "entretenimento",
    "gyms and fitness centers": "entretenimento",
    "gaming": "entretenimento",
    "video streaming": "entretenimento",
    "cinema, theater and concerts": "entretenimento",
    "tickets": "entretenimento",
    "gambling": "entretenimento",
    # Salário / Renda
    "income": "salario",
    "salary": "salario",
    # Investimentos
    "investments": "investimento",
    "mutual funds": "investimento",
    "proceeds interests and dividends": "investimento",
    "-": "outros",
}


# Pluggy categories that represent purchases / expenses.
# Credit-card statements on meu.pluggy.ai show purchases as POSITIVE amounts
# (convention: you owe this value).  We flip them to negative so the rest of
# the system treats them as expenses correctly.
# NOT included: transfer/income/investment categories (those are legitimately positive).
PURCHASE_PLUGGY_CATEGORIES: frozenset[str] = frozenset(
    {
        # Food
        "eating out",
        "food",
        "restaurant",
        "food delivery",
        "food and drinks",
        # Supermarket
        "groceries",
        "supermarket",
        # Shopping
        "shopping",
        "clothing",
        "electronics",
        "houseware",
        "kids and toys",
        "sports goods",
        "office supplies",
        "online shopping",
        "bookstore",
        # Transport
        "travel",
        "transport",
        "car",
        "fuel",
        "gas stations",
        "vehicle maintenance",
        "parking",
        "transportation",
        "taxi and ride-hailing",
        "tolls and in vehicle payment",
        "bicycle",
        "airport and airlines",
        "automotive",
        "accomodation",
        # Health
        "health and beauty",
        "health",
        "pharmacy",
        "healthcare",
        "optometry",
        "pet supplies and vet",
        # Services / bills / bank charges
        "services",
        "loans and financing",
        "taxes",
        "education",
        "home",
        "bank fees",
        "credit card",
        "telecommunications",
        "internet",
        "insurance",
        "rent",
        "tax on financial operations",
        "interests charged",
        "late payment and overdraft costs",
        "loans",
        "school",
        "university",
        # Entertainment
        "sports practice",
        "entertainment",
        "leisure",
        "digital services",
        "gyms and fitness centers",
        "gaming",
        "video streaming",
        "cinema, theater and concerts",
        "tickets",
        "gambling",
    }
)


def _make_id(*parts: str) -> str:
    key = "|".join(parts)
    return hashlib.sha256(key.encode()).hexdigest()[:24]


def _parse_amount(text: str) -> float:
    """Convert Brazilian currency string to float. Negative for expenses."""
    text = text.strip().replace("\xa0", " ")
    is_negative = text.startswith("-") or text.startswith("−")
    cleaned = re.sub(r"[^\d,]", "", text)
    if not cleaned:
        return 0.0
    cleaned = cleaned.replace(",", ".")
    if cleaned.count(".") > 1:
        parts = cleaned.rsplit(".", 1)
        cleaned = parts[0].replace(".", "") + "." + parts[1]
    value = float(cleaned)
    return -value if is_negative else value


def _parse_date(text: str) -> str:
    """Parse DD/MM/YYYY → ISO YYYY-MM-DD."""
    text = text.strip()
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if m:
        return f"{m.group(3)}-{m.group(2).zfill(2)}-{m.group(1).zfill(2)}"
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return text[:10]
    return datetime.now(UTC).date().isoformat()


def _map_category(pluggy_cat: str, description: str = "", amount: float = 0.0) -> str:
    """
    Map a Pluggy category + description + amount to an internal category_id.

    Priority (first layer that returns a value wins):
      1. Description-keyword overrides  — fixes Pluggy mis-classifications
                                          (PAGALEVE, fatura, salary keywords, …)
      2. Pluggy category map             — direct lookup in PLUGGY_CATEGORY_MAP
      3. Sign-based refinement           — positive generic "transfer" → receita/salario
      4. Description-based regex rules   — general fallback from rules.py
      5. "outros"                        — ultimate fallback
    """
    from backend.categorizer.rules import (
        SALARY_PATTERN,
        categorize_by_overrides,
        categorize_by_rules,
    )

    # 1. Description overrides (highest priority)
    if description:
        override = categorize_by_overrides(description)
        if override:
            return override

    # 2. Pluggy category map
    pluggy_mapped = PLUGGY_CATEGORY_MAP.get(pluggy_cat.lower().strip())

    # 3. Sign-based refinement — only for *ambiguous* transfer labels that may
    #    represent received payments, not own-account moves.
    #    "transfer - internal" / "same person transfer" are left as-is.
    _pcat = pluggy_cat.lower().strip()
    if (
        pluggy_mapped == "transferencia"
        and amount > 0
        and _pcat
        in (
            "transfers",
            "transfer - pix",
        )
    ):
        return (
            "salario"
            if (description and SALARY_PATTERN.search(description))
            else "receita"
        )

    # "outros" is the weakest Pluggy signal — don't short-circuit; let description
    # rules (layer 4) take precedence before falling back to the generic label.
    if pluggy_mapped and pluggy_mapped != "outros":
        return pluggy_mapped

    # 4. Fallback to general description-based regex rules
    if description:
        rule_cat = categorize_by_rules(description)
        if rule_cat:
            return rule_cat

    # 5. Ultimate fallback
    return "outros"


async def _extract_table_transactions(
    table: Any, account_id: str
) -> list[dict[str, Any]]:
    """
    Extract transactions from a table element.
    meu.pluggy.ai renders each transaction as 4 consecutive
    <tr class="table-row-data-mobile"> rows: Data, Descrição, Categoria, Valor.
    """
    transactions: list[dict[str, Any]] = []
    try:
        mobile_rows = await table.query_selector_all("tr.table-row-data-mobile")
        if not mobile_rows:
            return transactions

        for i in range(0, len(mobile_rows) - 3, 4):
            try:
                date_td = await mobile_rows[i].query_selector("td")
                desc_td = await mobile_rows[i + 1].query_selector("td")
                cat_td = await mobile_rows[i + 2].query_selector("td")
                amount_td = await mobile_rows[i + 3].query_selector("td")

                if not all([date_td, desc_td, amount_td]):
                    continue

                date_text = (await date_td.inner_text()).strip()
                desc_text = (await desc_td.inner_text()).strip().replace("\n", " ")
                cat_text = (await cat_td.inner_text()).strip() if cat_td else "-"
                amount_text = (await amount_td.inner_text()).strip()

                date = _parse_date(date_text)
                description = re.sub(r"\s+", " ", desc_text)
                amount = _parse_amount(amount_text)

                # Credit-card sign correction: Pluggy shows credit-card
                # purchases as positive amounts (convention: you owe this).
                # Flip to negative so the system treats them as expenses.
                # Exception: description overrides that classify as income
                # (estornos, reembolsos, etc.) must stay positive.
                from backend.categorizer.rules import categorize_by_overrides

                _desc_override = categorize_by_overrides(description)
                if _desc_override in ("receita", "salario"):
                    # Income — ensure positive regardless of Pluggy category
                    if amount < 0:
                        amount = -amount
                elif (
                    amount > 0
                    and cat_text.lower().strip() in PURCHASE_PLUGGY_CATEGORIES
                ):
                    amount = -amount

                category_id = _map_category(
                    cat_text, description=description, amount=amount
                )

                tx_id = _make_id(account_id, date, description, str(amount))
                transactions.append(
                    {
                        "id": tx_id,
                        "account_id": account_id,
                        "date": date,
                        "description": description,
                        "amount": amount,
                        "category_id": category_id,
                        "raw_data": json.dumps(
                            {
                                "date": date_text,
                                "description": desc_text,
                                "category": cat_text,
                                "amount": amount_text,
                            }
                        ),
                    }
                )
            except Exception as e:
                logger.debug(f"Skipping row {i}: {e}")
                continue
    except Exception as e:
        logger.warning(f"Error extracting table: {e}")

    return transactions


async def _handle_api_response(response: Any) -> None:
    """Intercept API responses from meu.pluggy.ai to capture structured data."""
    try:
        url = response.url
        # Capture account/item data from Pluggy's internal API
        if response.status == 200 and any(
            keyword in url
            for keyword in ("/api/items", "/api/accounts", "/accounts", "/items")
        ):
            content_type = response.headers.get("content-type", "")
            if "json" in content_type:
                body = await response.json()
                logger.info(f"[API_INTERCEPT] Captured response from: {url}")
                logger.debug(f"[API_INTERCEPT] Body keys: {list(body.keys()) if isinstance(body, dict) else type(body)}")

                # Handle array of accounts
                if isinstance(body, list):
                    for item in body:
                        if isinstance(item, dict) and "balance" in item:
                            _api_intercepted_accounts.append(item)
                            logger.info(
                                f"[API_INTERCEPT] Account: {item.get('name', '?')} "
                                f"balance={item.get('balance')} type={item.get('type', '?')}"
                            )
                # Handle single object or nested response
                elif isinstance(body, dict):
                    # Direct account object
                    if "balance" in body:
                        _api_intercepted_accounts.append(body)
                        logger.info(
                            f"[API_INTERCEPT] Account: {body.get('name', '?')} "
                            f"balance={body.get('balance')}"
                        )
                    # Nested results with accounts array
                    if "results" in body and isinstance(body["results"], list):
                        for item in body["results"]:
                            if isinstance(item, dict) and "balance" in item:
                                _api_intercepted_accounts.append(item)
                                logger.info(
                                    f"[API_INTERCEPT] Account: {item.get('name', '?')} "
                                    f"balance={item.get('balance')}"
                                )
                    # Items (connections/institutions)
                    if "connector" in body or "institution" in body:
                        _api_intercepted_items.append(body)
    except Exception as e:
        # Never let interception errors break the scraping flow
        logger.debug(f"[API_INTERCEPT] Error processing response: {e}")


def _enrich_accounts_from_api(
    accounts_data: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Enrich scraped account data with API-intercepted balances when DOM scraping returned 0."""
    if not _api_intercepted_accounts:
        logger.info("[API_INTERCEPT] No API data captured — using DOM-scraped values only.")
        return accounts_data

    logger.info(
        f"[API_INTERCEPT] {len(_api_intercepted_accounts)} accounts captured from API. "
        f"Enriching {len(accounts_data)} scraped accounts."
    )

    for acc in accounts_data:
        if acc["balance"] != 0.0:
            continue  # DOM scraping got a real value, keep it

        # Try to match by name similarity
        acc_name_lower = acc["name"].lower()
        best_match: Optional[dict[str, Any]] = None
        for api_acc in _api_intercepted_accounts:
            api_name = (api_acc.get("name") or "").lower()
            api_institution = (api_acc.get("institution", {}) or {}).get("name", "").lower() if isinstance(api_acc.get("institution"), dict) else ""
            # Match if API account name appears in scraped name, or vice versa
            if (
                api_name
                and (api_name in acc_name_lower or acc_name_lower in api_name)
            ) or (
                api_institution
                and api_institution in acc["institution"].lower()
            ):
                best_match = api_acc
                break

        if best_match and best_match.get("balance") is not None:
            old_balance = acc["balance"]
            acc["balance"] = float(best_match["balance"])
            logger.info(
                f"[API_INTERCEPT] Enriched '{acc['name']}': "
                f"{old_balance} → {acc['balance']}"
            )
            # Also enrich account_type if available
            api_type = best_match.get("type", "").lower()
            if "credit" in api_type:
                acc["account_type"] = "credit"
            elif "saving" in api_type:
                acc["account_type"] = "savings"
            elif "checking" in api_type or "bank" in api_type:
                acc["account_type"] = "checking"

    return accounts_data


async def scrape_accounts_and_transactions() -> dict[str, Any]:
    """
    Main scraping function. Navigates meu.pluggy.ai, extracts accounts + transactions.
    Uses a two-layer strategy:
      1. API interception — captures structured JSON from Pluggy's internal endpoints
      2. DOM scraping — fallback for parsing the rendered HTML
    """
    from playwright.async_api import async_playwright

    cookies: list[dict[str, Any]] = cfg.get("cookies", [])
    if not cookies:
        raise RuntimeError("No session cookies. Run 'financebr setup' first.")

    # Reset intercepted data for this run
    _api_intercepted_accounts.clear()
    _api_intercepted_items.clear()

    accounts_data: list[dict[str, Any]] = []
    all_transactions: list[dict[str, Any]] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        )
        await context.add_cookies(cookies)
        page = await context.new_page()

        # Register API response interceptor BEFORE navigating
        page.on("response", _handle_api_response)
        logger.info("[API_INTERCEPT] Response interceptor registered.")

        await page.goto(ACCOUNT_URL, wait_until="networkidle", timeout=30_000)

        # Session check — redirect to auth0 means expired session
        if "auth0.com" in page.url or page.url.rstrip("/").endswith("/login"):
            await browser.close()
            raise RuntimeError(
                "Session expired. Run 'financebr setup' to re-authenticate."
            )

        # Count how many account groups exist
        n_accounts = await page.get_by_text("Mostrar Detalhes").count()
        logger.info(f"Found {n_accounts} institution(s)")

        for i in range(n_accounts):
            try:
                # Re-navigate to fresh account list for each iteration
                await page.goto(ACCOUNT_URL, wait_until="networkidle", timeout=20_000)
                await page.wait_for_timeout(800)

                # Extract institution name from the card BEFORE clicking
                institution = await _get_institution_name(page, i)

                # Click the i-th "Mostrar Detalhes"
                btn = page.get_by_text("Mostrar Detalhes").nth(i)
                await btn.click()
                await page.wait_for_load_state("networkidle", timeout=15_000)
                await page.wait_for_timeout(2000)  # extra wait for lazy content

                logger.info(f"Processing institution: {institution}")

                # Find all sub-account transaction buttons
                tx_spans = page.locator("span.show-transactions")
                n_sub = await tx_spans.count()
                logger.info(f"  Sub-accounts with transactions: {n_sub}")

                for j in range(n_sub):
                    try:
                        sub_info = await _get_sub_account_info(page, j, institution)
                        account_id = _make_id(institution, str(j))

                        accounts_data.append(
                            {
                                "id": account_id,
                                "name": sub_info["name"],
                                "institution": institution,
                                "account_type": sub_info["account_type"],
                                "balance": sub_info["balance"],
                                "currency": "BRL",
                            }
                        )

                        # Count tables before expanding
                        tables_before = await page.locator("table").count()

                        # Click "Mostrar Transações"
                        await tx_spans.nth(j).click()
                        await page.wait_for_timeout(1500)

                        # Wait for a new table to appear
                        try:
                            await page.wait_for_function(
                                f"document.querySelectorAll('table').length > {tables_before}",
                                timeout=5_000,
                            )
                        except Exception:
                            pass

                        # Extract from the newly added table (last one)
                        all_tables = await page.query_selector_all("table")
                        if all_tables:
                            new_table = all_tables[-1]
                            txs = await _extract_table_transactions(
                                new_table, account_id
                            )
                            logger.info(
                                f"  {sub_info['name']}: {len(txs)} transactions"
                            )
                            all_transactions.extend(txs)

                    except Exception as e:
                        logger.warning(f"  Error on sub-account {j}: {e}")

            except Exception as e:
                logger.warning(f"Error processing institution {i}: {e}")

        await browser.close()

    # Enrich DOM-scraped accounts with API-intercepted data (especially balances)
    accounts_data = _enrich_accounts_from_api(accounts_data)

    # Log final summary
    for acc in accounts_data:
        if acc["balance"] == 0.0:
            logger.warning(
                f"⚠️  Account '{acc['name']}' has balance=0.0 after all extraction "
                f"strategies. This may indicate a scraping issue."
            )
        else:
            logger.info(f"✓ Account '{acc['name']}': balance={acc['balance']}")

    return {"accounts": accounts_data, "transactions": all_transactions}


async def _get_institution_name(page: Any, index: int) -> str:
    """Extract institution name from account list card at given index."""
    try:
        btn = page.get_by_text("Mostrar Detalhes").nth(index)
        name = await btn.evaluate(
            """el => {
                let p = el;
                for (let i = 0; i < 8; i++) {
                    p = p.parentElement;
                    if (!p) break;
                    const children = Array.from(p.children);
                    for (const child of children) {
                        const text = (child.innerText || '').trim().split('\\n')[0].trim();
                        if (text
                            && text.length > 1
                            && text.length < 60
                            && !text.includes('Mostrar')
                            && !text.includes('Baixar')
                            && !text.includes('atualiz')
                            && !text.includes('Conectar')
                        ) return text;
                    }
                }
                return 'Conta';
            }"""
        )
        return name.strip() or "Conta"
    except Exception:
        return f"Conta {index + 1}"


async def _get_sub_account_info(
    page: Any, index: int, institution: str
) -> dict[str, Any]:
    """Extract sub-account name, type and balance from detail page.

    Strategy:
      1. Walk up DOM from span.show-transactions to find the enclosing section.
      2. Parse all text lines looking for balance labels (PT + EN).
      3. Look for currency value in the NEXT 3 lines (not just 1).
      4. Also try direct regex scan for R$ values as last resort.
    """
    try:
        span = page.locator("span.show-transactions").nth(index)
        raw = await span.evaluate(
            """el => {
                let p = el;
                // Walk up to find the section boundary
                for (let i = 0; i < 10; i++) {
                    p = p.parentElement;
                    if (!p) break;
                    if (p.querySelectorAll('span.show-transactions').length === 1) break;
                }
                return p ? p.innerText : '';
            }"""
        )
        lines = [l.strip() for l in raw.splitlines() if l.strip()]

        # Log all extracted lines for debugging
        logger.debug(
            f"[DOM_EXTRACT] Sub-account {index} ({institution}) — "
            f"{len(lines)} lines: {lines[:20]}"
        )

        sub_name = institution
        balance = 0.0
        account_type = "checking"

        # Pass 1: find balance by looking for known balance labels (PT + EN).
        # After finding a label, look at the NEXT 3 lines for a currency value
        # (the value may not be immediately adjacent due to intermediate DOM nodes).
        balance_found = False
        lookahead = 0  # how many more lines to check after a label match
        for idx, line in enumerate(lines):
            if lookahead > 0:
                candidate = line.replace("\xa0", " ")
                # Match R$ values, or bare number values like 1.234,56
                if re.match(r"R\$\s*[\d.,]+", candidate) or (
                    re.match(r"-?[\d.,]+$", candidate) and "," in candidate
                ):
                    if re.match(r"R\$", candidate):
                        balance = _parse_amount(candidate)
                    else:
                        balance = _parse_amount(f"R$ {candidate}")
                    balance_found = True
                    logger.info(
                        f"[DOM_EXTRACT] Found balance via label: {balance} "
                        f"(line {idx}: '{line}')"
                    )
                    break
                lookahead -= 1
                continue

            # Check if this line is a balance label (case-insensitive, partial match)
            line_lower = line.lower().strip()
            for label in BALANCE_LABELS:
                if line_lower == label.lower() or line_lower.startswith(label.lower()):
                    lookahead = 3  # check next 3 lines for the value
                    break

        # Pass 1b: If label search failed, try direct scan for R$ values.
        # Take the FIRST R$ value as balance (common layout: name → balance → buttons).
        if not balance_found:
            currency_values: list[float] = []
            for line in lines:
                normalised = line.replace("\xa0", " ")
                if re.match(r"-?R\$\s*[\d.,]+", normalised):
                    val = _parse_amount(normalised)
                    currency_values.append(val)

            if currency_values:
                # Use the first value found — typically the balance
                balance = currency_values[0]
                balance_found = True
                logger.info(
                    f"[DOM_EXTRACT] Found balance via direct R$ scan: {balance} "
                    f"(from {len(currency_values)} values found)"
                )

        if not balance_found:
            logger.warning(
                f"⚠️  [DOM_EXTRACT] Could NOT extract balance for sub-account {index} "
                f"({institution}). Lines: {lines[:15]}. Will attempt API enrichment."
            )

        # Pass 2: find sub-account name and type from the first meaningful text line.
        skip = {
            "Mostrar Transações",
            "Ocultar Transações",
            "Limite disponível",
            "Data de vencimento",
        }
        # Add all balance labels to skip set
        skip.update(BALANCE_LABELS)
        for line in lines:
            if line in skip:
                continue
            normalised = line.replace("\xa0", " ")
            if re.match(r"-?R\$\s*[\d.,]+", normalised):
                continue
            if re.match(r"-?[\d.,]+$", normalised):
                continue
            if len(line) > 1 and len(line) < 60:
                sub_name = f"{institution} — {line}"
                if any(w in line.lower() for w in ("crédito", "credit", "cartão")):
                    account_type = "credit"
                elif any(w in line.lower() for w in ("poupança", "savings", "saving")):
                    account_type = "savings"
                break

        logger.info(
            f"[DOM_EXTRACT] Sub-account {index}: name='{sub_name}', "
            f"type={account_type}, balance={balance}"
        )
        return {"name": sub_name, "account_type": account_type, "balance": balance}
    except Exception as e:
        logger.warning(
            f"⚠️  [DOM_EXTRACT] Exception extracting sub-account {index} "
            f"({institution}): {e}. Returning defaults."
        )
        return {"name": institution, "account_type": "checking", "balance": 0.0}


async def recategorize_all() -> dict[str, int]:
    """Re-apply the full categorization pipeline to all existing transactions.

    For every transaction:
      1. Fixes the credit-card sign problem: purchases stored as positive are
         flipped to negative (idempotent — won't double-flip).
      2. Re-runs _map_category with the corrected amount so categories reflect
         the right sign.
      3. For transactions still in "outros", checks the merchant_categories
         cache (populated by the LLM categorizer) for a known match.

    Processes in batches of 500 to avoid loading everything into RAM.
    Returns {"categories_updated": N, "amounts_fixed": N}.
    """
    from sqlalchemy import func, select

    from backend.database import AsyncSessionLocal
    from backend.models import MerchantCategory, Transaction

    categories_updated = 0
    amounts_fixed = 0
    BATCH = 500

    async with AsyncSessionLocal() as session:
        # Count total for progress logging
        total = (await session.execute(select(func.count(Transaction.id)))).scalar_one()
        logger.info(f"[RECATEGORIZE] Processing {total} transactions in batches of {BATCH}")

        # Build merchant cache map once (key = merchant_pattern, value = category_id)
        merchant_cache_rows = await session.execute(select(MerchantCategory))
        merchant_cache: dict[str, str] = {
            r.merchant_pattern: r.category_id
            for r in merchant_cache_rows.scalars().all()
        }
        logger.info(f"[RECATEGORIZE] Loaded {len(merchant_cache)} merchant cache entries")

        offset = 0
        while True:
            result = await session.execute(
                select(Transaction).order_by(Transaction.id).offset(offset).limit(BATCH)
            )
            txs = result.scalars().all()
            if not txs:
                break

            for tx in txs:
                pluggy_cat = "-"
                if tx.raw_data:
                    raw = json.loads(tx.raw_data)
                    pluggy_cat = raw.get("category", "-")

                from backend.categorizer.rules import categorize_by_overrides

                _pcat = pluggy_cat.lower().strip()
                _desc_override = (
                    categorize_by_overrides(tx.description) if tx.description else None
                )

                if _desc_override in ("receita", "salario") and tx.amount < 0:
                    tx.amount = -tx.amount
                    amounts_fixed += 1
                elif (
                    _desc_override not in ("receita", "salario")
                    and tx.amount > 0
                    and _pcat in PURCHASE_PLUGGY_CATEGORIES
                ):
                    tx.amount = -tx.amount
                    amounts_fixed += 1

                # Re-apply categorization pipeline
                new_cat = _map_category(
                    pluggy_cat,
                    description=tx.description,
                    amount=tx.amount,
                )

                # Promote "outros" using LLM cache if available
                if new_cat == "outros" and tx.description:
                    cache_key = tx.description.lower()[:100]
                    cached_cat = merchant_cache.get(cache_key)
                    if cached_cat and cached_cat != "outros":
                        new_cat = cached_cat

                if new_cat != tx.category_id:
                    tx.category_id = new_cat
                    categories_updated += 1

            await session.commit()
            offset += BATCH

            processed = min(offset, total)
            if processed % 1000 == 0 or processed >= total:
                logger.info(
                    f"[RECATEGORIZE] {processed}/{total} processed | "
                    f"fixed={amounts_fixed}, recategorized={categories_updated}"
                )

    logger.info(
        f"[RECATEGORIZE] Done — amounts_fixed={amounts_fixed}, "
        f"categories_updated={categories_updated}"
    )
    return {"categories_updated": categories_updated, "amounts_fixed": amounts_fixed}


async def sync_all() -> dict[str, Any]:
    """
    Full sync: scrape → deduplicate → save to DB.
    Returns summary dict.
    """
    from datetime import UTC, datetime as dt

    from sqlalchemy import select
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert

    from backend.database import AsyncSessionLocal, init_db
    from backend.models import Account, SyncLog, Transaction

    await init_db()

    async with AsyncSessionLocal() as session:
        log = SyncLog(started_at=dt.now(UTC), status="running")
        session.add(log)
        await session.commit()
        await session.refresh(log)
        log_id = log.id

    try:
        data = await scrape_accounts_and_transactions()
        accounts_list = data["accounts"]
        transactions_list = data["transactions"]
        transactions_added = 0

        async with AsyncSessionLocal() as session:
            # Upsert accounts
            for acc in accounts_list:
                existing = await session.get(Account, acc["id"])
                if existing:
                    # Protect against overwriting a valid balance with 0.0
                    # when scraping fails to extract the real value
                    if acc["balance"] == 0.0 and existing.balance != 0.0:
                        logger.warning(
                            f"Keeping existing balance {existing.balance} for "
                            f"'{existing.name}' — scraper returned 0.0"
                        )
                    else:
                        existing.balance = acc["balance"]
                    # Always update name/type (may have improved)
                    existing.name = acc["name"]
                    existing.account_type = acc["account_type"]
                    existing.last_synced = dt.now(UTC)
                else:
                    session.add(
                        Account(
                            id=acc["id"],
                            name=acc["name"],
                            institution=acc["institution"],
                            account_type=acc["account_type"],
                            balance=acc["balance"],
                            currency=acc["currency"],
                            last_synced=dt.now(UTC),
                        )
                    )
            await session.commit()

            # Insert transactions (skip duplicates)
            for tx in transactions_list:
                existing = await session.get(Transaction, tx["id"])
                if existing:
                    continue
                session.add(
                    Transaction(
                        id=tx["id"],
                        account_id=tx["account_id"],
                        date=tx["date"],
                        description=tx["description"],
                        amount=tx["amount"],
                        category_id=tx.get("category_id") or "outros",
                        raw_data=tx.get("raw_data"),
                    )
                )
                transactions_added += 1
            await session.commit()

        async with AsyncSessionLocal() as session:
            log = await session.get(SyncLog, log_id)
            if log:
                log.finished_at = dt.now(UTC)
                log.status = "success"
                log.accounts_synced = len(accounts_list)
                log.transactions_added = transactions_added
            await session.commit()

        result = await recategorize_all()
        logger.info(
            f"Sign-fixed {result['amounts_fixed']} amounts, "
            f"updated {result['categories_updated']} categories"
        )

        return {
            "accounts": len(accounts_list),
            "transactions_added": transactions_added,
            "recategorized": result["categories_updated"] + result["amounts_fixed"],
        }

    except Exception as e:
        logger.error(f"Sync failed: {e}")
        async with AsyncSessionLocal() as session:
            log = await session.get(SyncLog, log_id)
            if log:
                log.finished_at = dt.now(UTC)
                log.status = "error"
                log.error_message = str(e)
            await session.commit()
        raise
