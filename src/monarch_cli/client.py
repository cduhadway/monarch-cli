"""Monarch Money API client wrapper."""

import asyncio
import uuid

import click
from aiohttp import ClientSession, CookieJar
from monarchmoney import MonarchMoney
from monarchmoney.monarchmoney import MonarchMoneyEndpoints

# Fix stale endpoint in monarchmoney 0.1.x (migrated from monarchmoney.com to monarch.com)
MonarchMoneyEndpoints.BASE_URL = "https://api.monarch.com"

LOGIN_URL = "https://api.monarch.com/auth/login/"

from .config import CONFIG_DIR, SESSION_FILE
from .models import Account, Transaction


def _run(coro):
    """Run an async coroutine synchronously."""
    return asyncio.run(coro)


def _ensure_dirs():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def _get_device_uuid() -> str:
    """Get or create a persistent device UUID."""
    uuid_file = CONFIG_DIR / "device_uuid"
    if uuid_file.exists():
        return uuid_file.read_text().strip()
    _ensure_dirs()
    device_id = str(uuid.uuid4())
    uuid_file.write_text(device_id)
    return device_id


def _login_headers() -> dict:
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Client-Platform": "web",
        "Origin": "https://app.monarch.com",
        "Referer": "https://app.monarch.com/",
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "device-uuid": _get_device_uuid(),
    }


def get_client() -> MonarchMoney:
    """Get an authenticated MonarchMoney client."""
    mm = MonarchMoney()
    if not SESSION_FILE.exists():
        click.echo("No session found. Run: monarch auth login")
        raise SystemExit(1)
    mm.load_session(str(SESSION_FILE))
    return mm


def _apply_token(mm: MonarchMoney, token: str):
    """Set auth token on the MonarchMoney client."""
    mm.set_token(token)
    mm._headers["Authorization"] = f"Token {token}"


async def _login_flow(email: str, password: str, mfa_secret: str | None = None) -> dict:
    """Full login flow using a single HTTP session to preserve Cloudflare cookies."""
    totp = None
    if mfa_secret:
        import oathtool
        totp = oathtool.generate_otp(mfa_secret)

    data = {
        "username": email,
        "password": password,
        "supports_mfa": True,
        "supports_email_otp": True,
        "trusted_device": False,
    }
    if totp:
        data["totp"] = totp

    jar = CookieJar()
    async with ClientSession(headers=_login_headers(), cookie_jar=jar) as session:
        # Step 1: Initial login attempt
        async with session.post(LOGIN_URL, json=data) as resp:
            body = await resp.json(content_type=None)

        error_code = str(body.get("error_code", "")).upper()

        # Step 2a: Handle MFA via authenticator app
        if "MFA" in error_code and "EMAIL" not in error_code:
            code = click.prompt("MFA code (from authenticator app)")
            data["totp"] = code
            async with session.post(LOGIN_URL, json=data) as resp:
                body = await resp.json(content_type=None)
            error_code = str(body.get("error_code", "")).upper()

        # Step 2b: Handle email OTP
        if "EMAIL_OTP" in error_code:
            click.echo("Check your email for a verification code.")
            code = click.prompt("Email verification code")
            data["email_otp"] = code
            async with session.post(LOGIN_URL, json=data) as resp:
                body = await resp.json(content_type=None)

        return body


def login(email: str, password: str, mfa_secret: str | None = None):
    """Login with email, password, and optional MFA."""
    _ensure_dirs()

    body = _run(_login_flow(email, password, mfa_secret))

    # Check for errors
    if "token" not in body:
        detail = body.get("detail", body.get("error_code", str(body)))
        click.echo(f"Login failed: {detail}")
        raise SystemExit(1)

    # Apply token and save session
    mm = MonarchMoney()
    mm._session_file = str(SESSION_FILE)
    _apply_token(mm, body["token"])
    mm.save_session(str(SESSION_FILE))
    SESSION_FILE.chmod(0o600)
    click.echo(f"Session saved to {SESSION_FILE}")


def fetch_accounts(mm: MonarchMoney) -> list[Account]:
    """Fetch all accounts."""
    data = _run(mm.get_accounts())
    accounts = []
    for a in data.get("accounts", []):
        accounts.append(Account(
            id=a["id"],
            name=a.get("displayName", ""),
            institution=a.get("institution", {}).get("name", "") if a.get("institution") else "",
            type=a.get("type", {}).get("display", "") if isinstance(a.get("type"), dict) else str(a.get("type", "")),
            subtype=a.get("subtype", {}).get("display", "") if isinstance(a.get("subtype"), dict) else str(a.get("subtype", "")),
            balance=a.get("currentBalance", 0.0) or 0.0,
            updated_at=a.get("updatedAt", ""),
            include_in_net_worth=a.get("includeInNetWorth", True),
        ))
    return accounts


def fetch_transactions(mm: MonarchMoney, start_date: str | None = None, end_date: str | None = None) -> list[Transaction]:
    """Fetch all transactions with pagination."""
    kwargs = {"limit": 500}
    if start_date:
        kwargs["start_date"] = start_date
    if end_date:
        kwargs["end_date"] = end_date

    # Paginate through all results
    all_txns = []
    offset = 0
    while True:
        kwargs["offset"] = offset
        data = _run(mm.get_transactions(**kwargs))
        page = data.get("allTransactions", {}).get("results", [])
        if not page:
            break
        all_txns.extend(page)
        total_count = data.get("allTransactions", {}).get("totalCount", 0)
        offset += len(page)
        if offset >= total_count:
            break

    transactions = []
    for t in all_txns:
        cat = t.get("category", {}) or {}
        cat_group = cat.get("group", {}) or {}
        acct = t.get("account", {}) or {}
        tags = [tag.get("name", "") for tag in (t.get("tags", []) or [])]

        transactions.append(Transaction(
            id=t["id"],
            date=t.get("date", ""),
            amount=t.get("amount", 0.0),
            merchant=t.get("merchant", {}).get("name", "") if t.get("merchant") else t.get("plaidName", ""),
            original_name=t.get("plaidName", "") or t.get("originalName", "") or "",
            category=cat.get("name", ""),
            category_group=cat_group.get("name", ""),
            account=acct.get("displayName", ""),
            account_id=acct.get("id", ""),
            notes=t.get("notes", "") or "",
            tags=tags,
            pending=t.get("pending", False),
            is_recurring=t.get("isRecurring", False),
        ))
    return transactions
