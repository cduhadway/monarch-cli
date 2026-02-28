"""Monarch Money API client wrapper."""

import asyncio

import click
from monarchmoney import MonarchMoney

from .config import CONFIG_DIR, SESSION_FILE
from .models import Account, Transaction


def _run(coro):
    """Run an async coroutine synchronously."""
    return asyncio.run(coro)


def _ensure_dirs():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def get_client() -> MonarchMoney:
    """Get an authenticated MonarchMoney client."""
    mm = MonarchMoney()
    if not SESSION_FILE.exists():
        click.echo("No session found. Run: monarch auth login")
        raise SystemExit(1)
    mm.load_session(str(SESSION_FILE))
    return mm


def login(email: str, password: str, mfa_secret: str | None = None):
    """Login with email, password, and optional MFA."""
    _ensure_dirs()
    mm = MonarchMoney()
    mm._session_file = str(SESSION_FILE)
    _run(mm.login(
        email=email,
        password=password,
        use_saved_session=False,
        save_session=True,
        mfa_secret_key=mfa_secret,
    ))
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
