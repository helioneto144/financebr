"""LLM-based categorization using Groq (Llama 3.3 70B)"""

import json
import logging

from backend import config as cfg

logger = logging.getLogger(__name__)

VALID_CATEGORIES = [
    "shopping",
    "ecommerce",
    "comida",
    "supermercado",
    "transporte",
    "saude",
    "entretenimento",
    "contas",
    "salario",
    "receita",
    "transferencia",
    "investimento",
    "outros",
]

SYSTEM_PROMPT = """\
Você é um categorizador de transações bancárias brasileiras.
Dado uma lista de descrições de transações, classifique cada uma nas categorias disponíveis.
Responda APENAS com um JSON válido no formato:
{"transações": [{"descricao": "...", "categoria": "..."}]}

Categorias disponíveis:
- shopping: Compras físicas em lojas
- ecommerce: Compras online (Amazon, Mercado Livre, Shopee, etc.)
- comida: Alimentação fora de casa, delivery (iFood, Rappi, etc.)
- supermercado: Supermercado, mercado, feira
- transporte: Uber, táxi, metrô, combustível, pedágio
- saude: Farmácia, hospital, consultas, plano de saúde
- entretenimento: Streaming, games, cinema, academia
- contas: Água, luz, gás, internet, aluguel, escola
- salario: Salário, holerite, pagamento de empregador fixo
- receita: Receita eventual — reembolso, freelance, cashback, vale, prêmio
- transferencia: PIX, TED, DOC, transferências entre contas próprias
- investimento: CDB, tesouro direto, fundos, corretoras
- outros: Qualquer coisa que não se encaixe nas anteriores
"""


async def get_cached_categories(descriptions: list[str]) -> dict[str, str]:
    """
    Look up previously-categorized descriptions in the merchant_categories cache.
    Returns dict {description: category_id} for any hits.
    """
    if not descriptions:
        return {}
    try:
        from backend.database import AsyncSessionLocal
        from backend.models import MerchantCategory

        hits: dict[str, str] = {}
        async with AsyncSessionLocal() as session:
            for desc in descriptions:
                key = desc.lower()[:100]
                cached = await session.get(MerchantCategory, key)
                if cached and cached.category_id in VALID_CATEGORIES:
                    hits[desc] = cached.category_id
        if hits:
            logger.info(f"[LLM_CACHE] {len(hits)}/{len(descriptions)} descriptions served from cache")
        return hits
    except Exception as e:
        logger.warning(f"[LLM_CACHE] Failed to read cache: {e}")
        return {}


async def categorize_batch_llm(descriptions: list[str]) -> dict[str, str]:
    """
    Categorize a batch of transaction descriptions using Groq.
    1. Checks the merchant_categories cache first.
    2. Only calls the LLM API for descriptions not found in cache.
    Returns dict {description: category_id}.
    """
    api_key = cfg.get("groq_api_key", "")
    if not api_key:
        logger.warning("Groq API key not configured; skipping LLM categorization")
        return {}

    # --- Cache lookup first ---
    cached = await get_cached_categories(descriptions)
    uncached = [d for d in descriptions if d not in cached]
    results: dict[str, str] = dict(cached)

    if not uncached:
        logger.info("[LLM_CACHE] All descriptions served from cache, no API call needed")
        return results

    logger.info(f"[LLM] {len(uncached)} descriptions to categorize via API ({len(cached)} from cache)")

    # Process uncached in batches of 20
    batch_size = 20
    for i in range(0, len(uncached), batch_size):
        batch = uncached[i : i + batch_size]
        batch_results = await _call_groq(batch, api_key)
        results.update(batch_results)

        # Cache results for future use
        await _cache_results(batch_results)

    return results


async def _call_groq(descriptions: list[str], api_key: str) -> dict[str, str]:
    """Call Groq API with a batch of descriptions."""
    try:
        from groq import AsyncGroq

        client = AsyncGroq(api_key=api_key)

        user_content = "Classifique estas transações:\n" + "\n".join(
            f"- {d}" for d in descriptions
        )

        response = await client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            temperature=0.1,
            max_tokens=1000,
        )

        content = response.choices[0].message.content or ""
        # Extract JSON from response
        json_match = content.find("{")
        json_end = content.rfind("}") + 1
        if json_match >= 0 and json_end > json_match:
            data = json.loads(content[json_match:json_end])
            results: dict[str, str] = {}
            for item in data.get("transações", []):
                desc = item.get("descricao", "")
                cat = item.get("categoria", "outros")
                if cat not in VALID_CATEGORIES:
                    cat = "outros"
                # Match back to original descriptions (fuzzy)
                for original in descriptions:
                    if (
                        desc.lower() in original.lower()
                        or original.lower() in desc.lower()
                    ):
                        results[original] = cat
                        break
            return results

    except Exception as e:
        logger.error(f"Groq API error: {e}")

    return {}


async def _cache_results(results: dict[str, str]) -> None:
    """Store LLM categorization results in merchant_categories table."""
    if not results:
        return
    try:
        from backend.database import AsyncSessionLocal
        from backend.models import MerchantCategory

        async with AsyncSessionLocal() as session:
            for description, category_id in results.items():
                key = description.lower()[:100]
                existing = await session.get(MerchantCategory, key)
                if not existing:
                    session.add(
                        MerchantCategory(
                            merchant_pattern=key,
                            category_id=category_id,
                            source="llm",
                        )
                    )
            await session.commit()
    except Exception as e:
        logger.warning(f"Failed to cache LLM results: {e}")
