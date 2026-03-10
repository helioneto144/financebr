"""GET/POST /api/insights — IA-generated financial insights"""

import calendar
import json
import logging
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_session
from backend.models import Category, Setting, Transaction
from backend.schemas import InsightOut, InsightsResponse

router = APIRouter(tags=["insights"])
logger = logging.getLogger(__name__)

INSIGHTS_CACHE_KEY = "insights_cache"

# Categories that represent internal money movement — excluded from income/expense totals
EXCLUDE_CATEGORIES = {"transferencia"}


# ── helpers ───────────────────────────────────────────────────────────────────


def _fmt(v: float) -> str:
    return f"R$ {v:_.2f}".replace("_", ".")


def _build_period_summary(rows: list[tuple]) -> dict:
    """
    Given a list of (Transaction, Category|None) tuples, return a summary dict:
      income, expenses, net, cat_totals, merchant_totals, top_transactions
    Transfers are excluded so that credit-card payments don't distort the numbers.
    """
    income = 0.0
    expenses = 0.0
    cat_totals: dict[str, float] = defaultdict(float)
    merchant_totals: dict[str, float] = defaultdict(float)
    top_txs: list[tuple] = []  # (date, description, amount, cat_name)

    for tx, cat in rows:
        if tx.category_id in EXCLUDE_CATEGORIES:
            continue
        cat_name = cat.name if cat else "Outros"
        if tx.amount >= 0:
            income += tx.amount
        else:
            amt = abs(tx.amount)
            expenses += amt
            cat_totals[cat_name] += amt
            merchant_totals[tx.description.strip()] += amt
            top_txs.append((tx.date, tx.description.strip(), amt, cat_name))

    top_txs.sort(key=lambda x: x[2], reverse=True)

    return {
        "income": income,
        "expenses": expenses,
        "net": income - expenses,
        "cat_totals": dict(cat_totals),
        "merchant_totals": dict(merchant_totals),
        "top_txs": top_txs[:8],
    }


def _top_lines(d: dict[str, float], n: int = 8, label_width: int = 38) -> str:
    items = sorted(d.items(), key=lambda x: x[1], reverse=True)[:n]
    if not items:
        return "  (sem dados)"
    return "\n".join(f"  {k[:label_width]:.<{label_width}} {_fmt(v)}" for k, v in items)


def _pct_change(new: float, old: float) -> str:
    if old == 0:
        return "N/A"
    diff = (new - old) / old * 100
    sign = "+" if diff >= 0 else ""
    return f"{sign}{diff:.1f}%"


# ── routes ────────────────────────────────────────────────────────────────────


@router.get("/insights", response_model=InsightsResponse)
async def get_insights(session: AsyncSession = Depends(get_session)):
    cached = await session.get(Setting, INSIGHTS_CACHE_KEY)
    if cached:
        try:
            data = json.loads(cached.value)
            return InsightsResponse(
                insights=[InsightOut(**i) for i in data["insights"]],
                generated_at=datetime.fromisoformat(data["generated_at"]),
            )
        except Exception:
            pass
    return InsightsResponse(insights=[], generated_at=None)


@router.post("/insights/generate", response_model=InsightsResponse)
async def generate_insights(session: AsyncSession = Depends(get_session)):
    from backend import config as cfg

    api_key = cfg.get("groq_api_key", "")
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail="Groq API key não configurada. Configure em Configurações.",
        )

    today = date.today()

    # ── date ranges ───────────────────────────────────────────────────────────
    curr_start = today.replace(day=1)
    curr_end = today

    prev_end = curr_start - timedelta(days=1)
    prev_start = prev_end.replace(day=1)

    year_start = today.replace(month=1, day=1)

    # ── fetch all transactions from Jan 1 in one query ────────────────────────
    result = await session.execute(
        select(Transaction, Category)
        .outerjoin(Category, Transaction.category_id == Category.id)
        .where(Transaction.date >= year_start.isoformat())
        .order_by(Transaction.date.desc())
    )
    all_rows: list[tuple] = result.all()

    if not all_rows:
        raise HTTPException(
            status_code=400,
            detail="Nenhuma transação encontrada. Faça um sync primeiro.",
        )

    # ── split by period ───────────────────────────────────────────────────────
    curr_iso = (curr_start.isoformat(), curr_end.isoformat())
    prev_iso = (prev_start.isoformat(), prev_end.isoformat())

    curr_rows = [(tx, c) for tx, c in all_rows if curr_iso[0] <= tx.date <= curr_iso[1]]
    prev_rows = [(tx, c) for tx, c in all_rows if prev_iso[0] <= tx.date <= prev_iso[1]]
    year_rows = all_rows  # already filtered to year_start

    curr = _build_period_summary(curr_rows)
    prev = _build_period_summary(prev_rows)
    ytd = _build_period_summary(year_rows)

    # ── derived metrics ───────────────────────────────────────────────────────
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_elapsed = today.day
    daily_avg = curr["expenses"] / days_elapsed if days_elapsed > 0 else 0.0
    projected = daily_avg * days_in_month
    savings_rate = (
        (curr["income"] - curr["expenses"]) / curr["income"] * 100
        if curr["income"] > 0
        else 0.0
    )

    # YTD monthly avg
    months_elapsed = today.month
    ytd_monthly_avg_exp = (
        ytd["expenses"] / months_elapsed if months_elapsed > 0 else 0.0
    )

    # biggest single expense this month
    biggest = curr["top_txs"][0] if curr["top_txs"] else None

    # ── month name ────────────────────────────────────────────────────────────
    months_pt = [
        "",
        "Janeiro",
        "Fevereiro",
        "Março",
        "Abril",
        "Maio",
        "Junho",
        "Julho",
        "Agosto",
        "Setembro",
        "Outubro",
        "Novembro",
        "Dezembro",
    ]
    curr_month_name = f"{months_pt[today.month]}/{today.year}"
    prev_month_name = f"{months_pt[prev_start.month]}/{prev_start.year}"

    # ── assemble prompt ───────────────────────────────────────────────────────
    top_cat_curr = _top_lines(curr["cat_totals"], n=8)
    top_merchants_curr = _top_lines(curr["merchant_totals"], n=8)
    top_txs_lines = (
        "\n".join(
            f"  {d}  {desc[:38]:.<38} {_fmt(amt)}  [{cat}]"
            for d, desc, amt, cat in curr["top_txs"][:6]
        )
        or "  (sem dados)"
    )

    prev_cat_top = _top_lines(prev["cat_totals"], n=5)
    ytd_cat_top = _top_lines(ytd["cat_totals"], n=6)

    savings_alert = ""
    if curr["income"] > 0 and savings_rate < 10:
        savings_alert = f"\n⚠️  ALERTA: taxa de poupança de {savings_rate:.1f}% está muito baixa (ideal ≥ 20%)."
    elif curr["income"] > 0 and savings_rate < 20:
        savings_alert = f"\n⚠️  ATENÇÃO: taxa de poupança de {savings_rate:.1f}% está abaixo do recomendado (20%)."

    prompt = f"""Você é um consultor financeiro pessoal brasileiro. Analise os dados abaixo e gere exatamente 5 insights ÚTEIS e ACIONÁVEIS em português.

══════════════════════════════════════════════
MÊS ATUAL: {curr_month_name}  ({days_elapsed} de {days_in_month} dias decorridos)
══════════════════════════════════════════════
Receita:               {_fmt(curr["income"])}
Despesas:              {_fmt(curr["expenses"])}
Saldo do mês:          {_fmt(curr["net"])}
Taxa de poupança:      {savings_rate:.1f}%
Média diária gasta:    {_fmt(daily_avg)}
Projeção até fim mês:  {_fmt(projected)}{savings_alert}

── TOP CATEGORIAS (mês atual) ──────────────
{top_cat_curr}

── TOP ESTABELECIMENTOS (mês atual) ────────
{top_merchants_curr}

── MAIORES GASTOS INDIVIDUAIS ──────────────
{top_txs_lines}

══════════════════════════════════════════════
MÊS ANTERIOR: {prev_month_name}
══════════════════════════════════════════════
Receita anterior:      {_fmt(prev["income"])}
Despesas anteriores:   {_fmt(prev["expenses"])}
Saldo anterior:        {_fmt(prev["net"])}
Variação de despesas vs mês atual: {_pct_change(curr["expenses"], prev["expenses"])}

── TOP CATEGORIAS (mês anterior) ───────────
{prev_cat_top}

══════════════════════════════════════════════
ANO ATÉ HOJE ({year_start.year})
══════════════════════════════════════════════
Total receitas:        {_fmt(ytd["income"])}
Total despesas:        {_fmt(ytd["expenses"])}
Saldo acumulado:       {_fmt(ytd["net"])}
Média mensal de gasto: {_fmt(ytd_monthly_avg_exp)}

── TOP CATEGORIAS (ano) ────────────────────
{ytd_cat_top}

══════════════════════════════════════════════
REGRAS PARA OS INSIGHTS:
1. Seja ESPECÍFICO — use valores e nomes reais dos dados acima
2. Cada insight: título curto + análise de 2-3 frases + dica prática acionável
3. Inclua pelo menos 1 insight sobre comparação com mês anterior
4. Inclua pelo menos 1 alerta ou projeção para o restante do mês
5. Se taxa de poupança < 20%, dedique 1 insight a isso
6. Mencione estabelecimentos/categorias pelo nome específico

Formato JSON obrigatório (sem texto fora do JSON):
{{"insights": [{{"id": "1", "title": "Título conciso", "body": "Análise em 2-3 frases com dados específicos e dica prática acionável."}}]}}"""

    # ── call Groq ─────────────────────────────────────────────────────────────
    try:
        from groq import AsyncGroq

        client = AsyncGroq(api_key=api_key)
        response = await client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Você é um consultor financeiro pessoal especializado em "
                        "finanças de brasileiros. Responda APENAS com JSON válido, "
                        "sem texto introdutório ou explicações fora do JSON."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.25,
            max_tokens=2000,
        )

        content = response.choices[0].message.content or ""

        # Extract JSON robustly — model sometimes wraps in markdown fences
        json_start = content.find("{")
        json_end = content.rfind("}") + 1
        if json_start < 0 or json_end <= json_start:
            raise ValueError(f"No JSON found in LLM response: {content[:200]}")

        data = json.loads(content[json_start:json_end])
        now = datetime.now(UTC)

        insights = [
            InsightOut(
                id=str(item.get("id", i + 1)),
                title=item.get("title", ""),
                body=item.get("body", ""),
                generated_at=now,
            )
            for i, item in enumerate(data.get("insights", []))
        ]

        if not insights:
            raise ValueError("LLM returned empty insights list")

        # ── cache result ──────────────────────────────────────────────────────
        cache_data = {
            "insights": [i.model_dump(mode="json") for i in insights],
            "generated_at": now.isoformat(),
        }
        existing = await session.get(Setting, INSIGHTS_CACHE_KEY)
        if existing:
            existing.value = json.dumps(cache_data)
        else:
            session.add(Setting(key=INSIGHTS_CACHE_KEY, value=json.dumps(cache_data)))
        await session.commit()

        return InsightsResponse(insights=insights, generated_at=now)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Insights generation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao gerar insights: {str(e)}",
        )
