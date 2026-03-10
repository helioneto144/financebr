"""Login via magic link using Playwright — auth flow must START within Playwright."""
import asyncio
import logging
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)

BASE_URL = "https://meu.pluggy.ai"
ACCOUNT_URL = f"{BASE_URL}/account"


async def authenticate_full_flow(
    email: str,
    get_magic_link: Callable[[], Awaitable[str]],
) -> list[dict[str, Any]]:
    """
    Full auth flow inside a single Playwright context:

    1. Navigate to meu.pluggy.ai/account → triggers NextAuth → Auth0 redirect.
       This sets the `next-auth.pkce.code_verifier` cookie on meu.pluggy.ai,
       which is required for the callback to succeed.
    2. Fill email on Auth0 Universal Login and submit.
    3. Auth0 sends a magic link to the user's email.
    4. Caller provides the magic link via `get_magic_link()`.
    5. Navigate to the magic link IN THE SAME Playwright context.
    6. Auth0 validates → redirects to meu.pluggy.ai/api/auth/callback.
    7. NextAuth finds the PKCE cookie → exchanges code → sets session cookie.
    8. Return all cookies (includes meu.pluggy.ai session).
    """
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            # Realistic user agent to avoid bot detection
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = await context.new_page()

        # ── Step 1: Trigger Auth0 redirect ──────────────────────────────────
        logger.info("Navigating to account page to trigger auth redirect...")
        await page.goto(ACCOUNT_URL, wait_until="networkidle", timeout=30_000)

        current = page.url
        logger.info(f"Redirected to: {current}")

        # ── Step 2: Fill email on Auth0 Universal Login ──────────────────────
        if "auth0.com" in current:
            try:
                await _fill_email_on_auth0(page, email)
                print(f"  >> Formulário enviado. Auth0 vai enviar um novo email para {email}.")
                logger.info(f"Email submitted, now at: {page.url}")
            except Exception as e:
                print(f"  >> Aviso: não consegui preencher o formulário automaticamente: {e}")
                print(f"  >> Abra https://meu.pluggy.ai manualmente, faça login com {email},")
                print(f"     e cole o magic link do NOVO email abaixo.")
                logger.warning(f"Could not auto-fill email on Auth0: {e}")
        elif "meu.pluggy.ai" in current:
            # App has its own login page — try to find email input there
            try:
                await _fill_email_generic(page, email)
            except Exception as e:
                logger.warning(f"Could not fill email on app login: {e}")

        # ── Step 3-4: Get magic link from user ───────────────────────────────
        magic_link = await get_magic_link()

        if not magic_link or not magic_link.strip():
            logger.warning("No magic link provided")
            cookies = await context.cookies()
            await browser.close()
            return cookies

        # ── Step 5: Navigate to magic link IN SAME context ───────────────────
        logger.info("Navigating to magic link in same browser context...")
        try:
            await page.goto(magic_link.strip(), wait_until="networkidle", timeout=30_000)
        except Exception as e:
            logger.warning(f"Navigation to magic link partially failed: {e}")

        # Wait for redirect back to meu.pluggy.ai
        try:
            await page.wait_for_url(f"{BASE_URL}/**", timeout=20_000)
        except Exception:
            pass

        logger.info(f"After magic link, at: {page.url}")

        # ── Step 7-8: Navigate to account to finalize session ────────────────
        if "auth0.com" not in page.url:
            try:
                await page.goto(ACCOUNT_URL, wait_until="networkidle", timeout=20_000)
            except Exception:
                pass

        final_url = page.url
        cookies = await context.cookies()
        await browser.close()

        pluggy_cookies = [c for c in cookies if "pluggy.ai" in c.get("domain", "")]
        logger.info(
            f"Auth complete. Final URL: {final_url}. "
            f"Total cookies: {len(cookies)}, meu.pluggy.ai cookies: {len(pluggy_cookies)}"
        )
        return cookies


async def _fill_email_on_auth0(page: Any, email: str) -> None:
    """Fill email in Auth0 Universal Login form.

    Auth0 renders its form via JS, so we must WAIT for the element to be
    visible — is_visible() returns immediately without waiting.
    """
    # Combined selector covers meu.pluggy.ai's form (type=email, name=email)
    # as well as other Auth0 UL variants (name=username)
    email_input = page.locator(
        "input[type='email'], input[name='email'], input[name='username']"
    ).first

    # Wait up to 15 s for Auth0's JS to render the form
    await email_input.wait_for(state="visible", timeout=15_000)
    await email_input.fill(email)

    # Click the submit button (text "Enviar" on meu.pluggy.ai)
    submit = page.locator("button[type='submit']").first
    try:
        await submit.wait_for(state="visible", timeout=5_000)
        await submit.click()
    except Exception:
        await email_input.press("Enter")

    # Wait for Auth0 to process and show the "check your email" screen
    await page.wait_for_load_state("networkidle", timeout=15_000)


async def _fill_email_generic(page: Any, email: str) -> None:
    """Try to fill email in a generic login form."""
    for sel in ["input[type='email']", "input[name='email']"]:
        try:
            el = page.locator(sel).first
            if await el.is_visible(timeout=3_000):
                await el.fill(email)
                await el.press("Enter")
                await page.wait_for_load_state("networkidle", timeout=10_000)
                return
        except Exception:
            continue
