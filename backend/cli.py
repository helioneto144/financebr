"""Setup wizard and CLI commands via Click"""

import asyncio
import sys

import click
import uvicorn

from backend import config as cfg


@click.group()
def cli() -> None:
    """FinanceBR - Gerenciador de Finanças Pessoais"""


@cli.command()
def setup() -> None:
    """Wizard de configuração inicial"""
    click.echo("\n  FinanceBR — Setup\n")
    click.echo("  [1/5] Bem-vindo ao FinanceBR!\n")

    # Email
    click.echo("  [2/5] Configuração do meu.pluggy.ai")
    current_config = cfg.load_config()
    email = click.prompt(
        "  Digite seu email do meu.pluggy.ai",
        default=current_config.get("email", ""),
    )
    cfg.set_value("email", email)

    # Auth flow — must run entirely within one Playwright context
    click.echo("\n  Iniciando sessão no meu.pluggy.ai via Playwright...")
    click.echo(
        "  >> Um browser headless vai navegar para o site e preencher seu email."
    )
    click.echo(
        "  >> Aguarde o NOVO email de magic link chegar (pode levar ~10s) e cole o link abaixo."
    )
    click.echo("  >> IMPORTANTE: use o link do NOVO email, não de emails anteriores.\n")

    cookies = asyncio.run(_auth_flow(email))
    if cookies:
        # Check we actually got a meu.pluggy.ai session cookie
        session_cookies = [c for c in cookies if "pluggy.ai" in c.get("domain", "")]
        if session_cookies:
            cfg.set_value("cookies", cookies)
            click.echo(
                f"  >> Autenticado! ({len(session_cookies)} cookies de sessão salvos)"
            )
        else:
            cfg.set_value("cookies", cookies)
            click.echo(
                "  >> Cookies salvos (verificação de sessão pendente — tente 'financebr sync')"
            )
    else:
        click.echo(
            "  >> Sem cookies. Execute 'financebr setup' novamente para autenticar."
        )

    # Groq API key
    click.echo("\n  [3/5] Configuração do Groq (IA para categorização)")
    click.echo("  Obtenha sua API key gratuita em console.groq.com")
    groq_key = click.prompt(
        "  Digite sua Groq API key (ou Enter para pular)",
        default=current_config.get("groq_api_key", ""),
        hide_input=True,
    )
    if groq_key.strip():
        cfg.set_value("groq_api_key", groq_key.strip())
        click.echo("  >> Groq API key salva!")

    # Init DB
    click.echo("\n  [4/5] Criando banco de dados...")
    try:
        from backend.database import init_db

        asyncio.run(init_db())
        click.echo(f"  >> Banco criado em {cfg.DB_FILE}")
    except Exception as e:
        click.echo(f"  >> Erro ao criar banco: {e}")
        sys.exit(1)

    # First sync
    click.echo("\n  [5/5] Primeira sincronização...")
    saved_cookies = cfg.get("cookies", [])
    if not saved_cookies:
        click.echo(
            "  >> Sem cookies de sessão. Execute 'financebr sync' após autenticar."
        )
    else:
        try:
            from backend.scraper.transactions import sync_all

            result = asyncio.run(sync_all())
            click.echo(f"  >> {result['accounts']} contas encontradas")
            click.echo(f"  >> {result['transactions_added']} transações adicionadas")
        except Exception as e:
            click.echo(f"  >> Erro no sync: {e}")

    click.echo(
        "\n  Setup concluído! Execute 'financebr start' para iniciar o servidor.\n"
    )


async def _auth_flow(email: str) -> list[dict]:
    """Run the full Playwright auth flow, prompting for magic link mid-flow."""
    from backend.scraper.auth import authenticate_full_flow

    async def get_magic_link() -> str:
        # Block on stdin without blocking the event loop
        click.echo("  >> Email enviado! Verifique sua caixa de entrada.")
        link = await asyncio.to_thread(
            click.prompt,
            "  Cole o magic link recebido por email",
        )
        return link

    try:
        return await authenticate_full_flow(email, get_magic_link)
    except Exception as e:
        click.echo(f"  >> Erro na autenticação: {e}")
        return []


@cli.command()
@click.option("--port", default=None, type=int, help="Porta do servidor")
@click.option(
    "--dev",
    is_flag=True,
    default=False,
    help="Modo desenvolvimento: habilita auto-reload ao detectar mudanças de código",
)
def start(port: int | None, dev: bool) -> None:
    """Inicia o servidor na porta 5666"""
    conf = cfg.load_config()
    p = port or conf.get("port", 5666)

    asyncio.run(_init_db())

    if dev:
        click.echo(f"\n  FinanceBR [DEV] rodando em http://localhost:{p}")
        click.echo(
            "  Auto-reload ativado — o servidor reinicia ao salvar arquivos Python.\n"
        )
    else:
        click.echo(f"\n  FinanceBR rodando em http://localhost:{p}\n")

    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=p,
        reload=dev,
        log_level="info" if dev else "warning",
    )


@cli.command()
def sync() -> None:
    """Sincronização manual com meu.pluggy.ai"""
    cookies = cfg.get("cookies", [])
    if not cookies:
        click.echo("  >> Sem sessão ativa. Execute 'financebr setup' primeiro.")
        sys.exit(1)

    click.echo("  >> Iniciando sync...")
    try:
        from backend.scraper.transactions import sync_all

        result = asyncio.run(sync_all())
        click.echo(f"  >> {result['accounts']} contas sincronizadas")
        click.echo(f"  >> {result['transactions_added']} novas transações")
    except Exception as e:
        click.echo(f"  >> Erro: {e}")
        sys.exit(1)


@cli.command()
def recategorize() -> None:
    """Re-aplica PLUGGY_CATEGORY_MAP a todas as transações existentes"""
    click.echo("  >> Recategorizando transações existentes...")
    try:
        from backend.database import init_db
        from backend.scraper.transactions import recategorize_all

        async def _run() -> dict:
            await init_db()
            return await recategorize_all()

        result = asyncio.run(_run())
        click.echo(
            f"  >> {result['amounts_fixed']} sinais corrigidos (compras de cartão → despesa)."
        )
        click.echo(f"  >> {result['categories_updated']} categorias atualizadas.")
    except Exception as e:
        click.echo(f"  >> Erro: {e}")
        sys.exit(1)


@cli.command()
def status() -> None:
    """Status do último sync"""
    try:
        from sqlalchemy import select

        from backend.database import AsyncSessionLocal, init_db
        from backend.models import SyncLog

        async def _get_status() -> None:
            await init_db()
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(SyncLog).order_by(SyncLog.started_at.desc()).limit(1)
                )
                log = result.scalar_one_or_none()
                if not log:
                    click.echo("  >> Nenhum sync registrado ainda.")
                    return
                click.echo(f"  Status: {log.status}")
                click.echo(f"  Iniciado: {log.started_at}")
                if log.finished_at:
                    click.echo(f"  Finalizado: {log.finished_at}")
                click.echo(f"  Contas: {log.accounts_synced}")
                click.echo(f"  Transações adicionadas: {log.transactions_added}")
                if log.error_message:
                    click.echo(f"  Erro: {log.error_message}")

        asyncio.run(_get_status())
    except Exception as e:
        click.echo(f"  >> Erro: {e}")


async def _init_db() -> None:
    from backend.database import init_db

    await init_db()
