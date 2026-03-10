"""Rule-based categorization: regex → category_id"""

import re
from typing import Optional

# Rules are evaluated in order; first match wins
RULES: list[tuple[str, str]] = [
    # Salary / income
    (r"salario|salário|pagamento\s+sal|holerite|folha\s+pag", "salario"),
    (r"dividendo|rendimento|juros\s+sobre\s+capital|jcp", "investimento"),
    # Transfer
    (
        r"pix\s+recebido|ted\s+recebida|transferencia\s+recebida|transf\.\s*entrada",
        "transferencia",
    ),
    (r"pix|ted|doc|transferencia|transf\b", "transferencia"),
    # Investment
    (
        r"tesouro\s+direto|cdb|lci|lca|fundo\s+de\s+invest|xp\s+invest|btg|rico|clear|modal|nu\s+invest",
        "investimento",
    ),
    # Transport
    (r"uber|99\s*taxi|cabify|lyft|taxi|99pop|indriver", "transporte"),
    (
        r"metro|metrô|cptm|onibus|ônibus|brt|bilhete\s+unico|sptrans|rodoviaria",
        "transporte",
    ),
    (
        r"combustivel|gasolina|etanol|postos?|shell|ipiranga|petrobras|ale\s+combustiv",
        "transporte",
    ),
    (r"estacionamento|parking|autopark|estapar", "transporte"),
    (r"pedagio|pedágio|sem\s+parar|veloe|conect\s+car", "transporte"),
    # Food delivery
    (r"ifood|rappi|uber\s*eats|james\s+delivery|loggi\s+food|aiqfome", "comida"),
    (
        r"restaurante|lanchonete|pizzaria|hamburger|hambúrguer|sushi|japonês|japones|churrascaria",
        "comida",
    ),
    (r"cafe|café|cafeteria|padaria|pastelaria|açaí|acai", "comida"),
    # Supermarket — MUST come after ecommerce rule to avoid false match on 'Mercado Livre'
    (
        r"(?:super)?mercado(?!\s*livre)|carrefour|extra\b|pão\s+de\s+açúcar|pao\s+de\s+acucar|big\b|atacad[aã]o|sams?\s+club|costco|atacarejo",
        "supermercado",
    ),
    (r"hortifruti|quitanda|feira\b|verduras|frutas\b", "supermercado"),
    # Health
    (
        r"farmacia|farmácia|drogaria|drogasil|ultrafarma|pacheco|drogaraia|nissei|panvel",
        "saude",
    ),
    (
        r"hospital|clinica|clínica|consultorio|consultório|laboratorio|laboratório|exame\b|ultrasson|raio\s*x",
        "saude",
    ),
    (
        r"plano\s+de\s+saude|unimed|amil|sulamerica|bradesco\s+saude|hapvida|notredame|gndi",
        "saude",
    ),
    (r"odonto|dentista|ortodontia|implante\s+dental", "saude"),
    # Entertainment
    (
        r"netflix|spotify|amazon\s+prime|disney|hbo|paramount|globoplay|apple\s+tv|crunchyroll|deezer",
        "entretenimento",
    ),
    (
        r"steam|playstation|xbox|nintendo|nuuvem|fanatical|humble\s+bundle|game\b|jogo\b",
        "entretenimento",
    ),
    (
        r"cinema|cine\b|ingresso|ticketmaster|eventim|sympla|shows?\b|teatro\b|museu\b",
        "entretenimento",
    ),
    (r"academia|gym|crossfit|smartfit|bodytech|bio\s+ritmo", "entretenimento"),
    # E-commerce — MUST come before supermercado because "Mercado Livre" contains "mercado"
    (
        r"amazon\b|mercado\s*livre|shopee|americanas|casas\s+bahia|magazine\s+luiza|magalu|submarino|extra\s+com|aliexpress|shein|netshoes",
        "ecommerce",
    ),
    (r"lojas?\s+americanas|ponto\s+frio|fast\s+shop|kabum|terabyte\b", "ecommerce"),
    # Supermarket — explicit negative: mercado livre is ecommerce, not supermercado
    (
        r"(?:super)?mercado(?!\s*livre)|carrefour|extra\b|pão\s+de\s+açúcar|pao\s+de\s+acucar|big\b|atacad[aã]o|sams?\s+club|costco|atacarejo",
        "supermercado",
    ),
    (r"hortifruti|quitanda|feira\b|verduras|frutas\b", "supermercado"),
    # Shopping (physical retail)
    (
        r"shopping\b|lojas?\s+renner|riachuelo|c&a\b|zara\b|h&m\b|hm\b|cea\b",
        "shopping",
    ),
    (r"leroy\s+merlin|castorama|telhanorte|tok\s*stok|etna\b|mobly", "shopping"),
    # Utilities / bills
    (r"agua\b|água\b|sabesp|saneago|sanasa|cedae|cagece|embasa", "contas"),
    (r"gas\b|gás\b|comgas|minas\s+gas|ultragaz|supergasbras", "contas"),
    (
        r"internet|banda\s+larga|vivo\b|claro\b|tim\b|oi\b|net\b|sky\b|algar|nextel|sercomtel",
        "contas",
    ),
    (r"celular|telefone|telecom|plano\s+m[oó]vel", "contas"),
    (
        r"aluguel|condomin|iptu|ipva\b|seguro\b|seguradora\b|porto\s+seguro|sulamérica\s+seg",
        "contas",
    ),
    (
        r"escola|colegio|colégio|faculdade|universidade|mensalidade\s+escolar|ensino",
        "contas",
    ),
]

_COMPILED: list[tuple[re.Pattern[str], str]] = [
    (re.compile(pattern, re.IGNORECASE), cat) for pattern, cat in RULES
]


def categorize_by_rules(description: str) -> Optional[str]:
    """Return category_id if a rule matches, else None."""
    for pattern, category_id in _COMPILED:
        if pattern.search(description):
            return category_id
    return None


# ── Description-keyword overrides ────────────────────────────────────────────
# Evaluated BEFORE the Pluggy category map to fix Pluggy mis-classifications.
# Ordered by specificity; first match wins.
DESCRIPTION_OVERRIDES: list[tuple[str, str]] = [
    # BNPL / buy-now-pay-later platforms
    (r"\bpagaleve\b", "contas"),
    # Credit-card invoice payments — internal money movement, not a real expense
    (r"pagamento\s+(de\s+)?(fatura|cartao|cartão)", "transferencia"),
    (
        r"fatura\s+\w*\s*(itau|ita[uú]|bradesco|nubank|inter|c6|next|xp\b|btg"
        r"|santander|caixa|safra|sicoob|sicredi)",
        "transferencia",
    ),
    # Bank-to-bank payments (e.g. Nubank paying Itaú bill — Pluggy mislabels as Investments)
    (
        r"pagamento\s+efetuado.*?(itau|ita[uú]|bradesco|nubank|inter|c6|next"
        r"|xp\b|btg|santander|caixa|safra|sicoob|sicredi|banco\s+do\s+brasil|\bbb\b)",
        "transferencia",
    ),
    # Outgoing transfers to bank institutions (also mislabelled as Investments by Pluggy)
    (
        r"transfer[eê]ncia\s+enviada.*?(itau|ita[uú]|bradesco|nubank|inter|c6|next"
        r"|xp\b|btg|santander|caixa|safra|sicoob|sicredi|banco\s+do\s+brasil|\bbb\b"
        r"|unibanco|holding)",
        "transferencia",
    ),
    # Nubank / fintechs invoice payment detection (common patterns)
    (r"pagamento\s+recebido\s+nubank", "transferencia"),
    (r"\bnubank\b.*\bpagamento\b", "transferencia"),
    # Credit-card minimum payment label from Itaú
    (r"pgto\s+(min|m[ií]nimo)[\s\-]", "transferencia"),
    # Salary — catches salary PIX/TED even when Pluggy labels them as "Transfers"
    (r"salario|salário|holerite|folha\s+pag|pagamento\s+sal", "salario"),
    # Investment operations — include accented variants (Aplicação, Aplicação)
    (r"\bresgate\b", "investimento"),
    (r"\baplicac[aã]o\b|\baplicaç[aã]o\b", "investimento"),
    # Refunds / chargebacks / reimbursements → income (not salary, not expense)
    (r"\bestorno\b", "receita"),
    (r"reembolso|ressarcimento|devolu[cç][aã]o", "receita"),
]

_COMPILED_OVERRIDES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(p, re.IGNORECASE), cat) for p, cat in DESCRIPTION_OVERRIDES
]

# Exported pattern used by _map_category for sign-based salary detection
SALARY_PATTERN: re.Pattern[str] = re.compile(
    r"salario|salário|holerite|folha|pagamento\s+sal",
    re.IGNORECASE,
)


def categorize_by_overrides(description: str) -> Optional[str]:
    """
    Check description against high-priority overrides (to fix Pluggy errors).
    Returns category_id on first match, or None if no override applies.
    These run BEFORE the Pluggy category map.
    """
    for pattern, cat_id in _COMPILED_OVERRIDES:
        if pattern.search(description):
            return cat_id
    return None
