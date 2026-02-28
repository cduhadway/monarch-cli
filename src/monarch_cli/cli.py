"""Click CLI for monarch-cli."""

from datetime import date, timedelta

import click

from .config import DEFAULT_TRANSACTION_DAYS


def _parse_date(s: str) -> date:
    return date.fromisoformat(s)


@click.group()
def cli():
    """Financial review CLI powered by Monarch Money."""
    pass


# --- Auth ---

@cli.group()
def auth():
    """Manage Monarch Money authentication."""
    pass


@auth.command("login")
@click.option("--email", prompt="Monarch email", help="Your Monarch Money email.")
@click.option("--password", prompt="Password", hide_input=True, help="Your Monarch Money password.")
@click.option("--mfa-secret", default=None, help="TOTP secret key for automated MFA.")
def auth_login(email: str, password: str, mfa_secret: str | None):
    """Login with email, password, and optional MFA."""
    from .client import login
    login(email, password, mfa_secret)


@auth.command("check")
def auth_check():
    """Verify session is still valid."""
    from .client import get_client, _run, fetch_accounts
    try:
        mm = get_client()
        accounts = fetch_accounts(mm)
        click.echo(f"Session valid. {len(accounts)} accounts accessible.")
    except Exception as e:
        click.echo(f"Session invalid: {e}")
        raise SystemExit(1)


# --- Sync ---

@cli.command()
@click.option("--days", default=DEFAULT_TRANSACTION_DAYS, help="Number of days of transactions to fetch.")
def sync(days: int):
    """Download accounts and transactions from Monarch Money."""
    from .client import get_client, fetch_accounts, fetch_transactions
    from . import store

    mm = get_client()
    start = (date.today() - timedelta(days=days)).isoformat()
    end = date.today().isoformat()

    click.echo(f"Fetching accounts...")
    accounts = fetch_accounts(mm)
    click.echo(f"  {len(accounts)} accounts")

    click.echo(f"Fetching transactions (last {days} days)...")
    transactions = fetch_transactions(mm, start_date=start, end_date=end)
    click.echo(f"  {len(transactions)} transactions")

    store.save(accounts, transactions, days)
    click.echo("Sync complete.")


# --- Accounts ---

@cli.command()
@click.option("--pretty", is_flag=True, help="Rich table output instead of JSON.")
def accounts(pretty: bool):
    """Show linked accounts and balances."""
    from . import store
    from .output import format_accounts_pretty, format_accounts_json

    data = _require_sync()
    if pretty:
        format_accounts_pretty(data.accounts)
    else:
        click.echo(format_accounts_json(data.accounts))


# --- Transactions ---

@cli.command()
@click.option("--start", default=None, help="Start date (YYYY-MM-DD).")
@click.option("--end", default=None, help="End date (YYYY-MM-DD).")
@click.option("--category", default=None, help="Filter by category (substring match).")
@click.option("--account", default=None, help="Filter by account (substring match).")
@click.option("--search", default=None, help="Search merchant/name/notes.")
@click.option("--min-amount", default=None, type=float, help="Minimum absolute amount.")
@click.option("--max-amount", default=None, type=float, help="Maximum absolute amount.")
@click.option("--limit", default=None, type=int, help="Max transactions to show.")
@click.option("--pretty", is_flag=True, help="Rich table output instead of JSON.")
def transactions(start, end, category, account, search, min_amount, max_amount, limit, pretty):
    """List and filter transactions from local data."""
    from .analysis import filter_transactions
    from .output import format_transactions_pretty, format_transactions_json

    data = _require_sync()
    result = filter_transactions(
        data.transactions,
        start=_parse_date(start) if start else None,
        end=_parse_date(end) if end else None,
        category=category,
        account=account,
        search=search,
        min_amount=min_amount,
        max_amount=max_amount,
    )
    result.sort(key=lambda t: t.date, reverse=True)
    if limit:
        result = result[:limit]

    if pretty:
        format_transactions_pretty(result)
    else:
        click.echo(format_transactions_json(result))


# --- Cashflow ---

@cli.command()
@click.option("--start", default=None, help="Start date (YYYY-MM-DD).")
@click.option("--end", default=None, help="End date (YYYY-MM-DD).")
@click.option("--pretty", is_flag=True, help="Rich table output instead of JSON.")
def cashflow(start, end, pretty):
    """Income vs expenses breakdown."""
    from .analysis import cashflow as compute_cashflow, filter_transactions
    from .output import format_cashflow_pretty, format_cashflow_json

    data = _require_sync()
    txns = filter_transactions(
        data.transactions,
        start=_parse_date(start) if start else None,
        end=_parse_date(end) if end else None,
    )

    period = ""
    if start or end:
        period = f"{start or '...'} to {end or '...'}"

    result = compute_cashflow(txns, period=period)

    if pretty:
        format_cashflow_pretty(result)
    else:
        click.echo(format_cashflow_json(result))


# --- Spending ---

@cli.command()
@click.option("--start", default=None, help="Start date (YYYY-MM-DD).")
@click.option("--end", default=None, help="End date (YYYY-MM-DD).")
@click.option("--top", default=20, help="Number of categories to show.")
@click.option("--pretty", is_flag=True, help="Rich table output instead of JSON.")
def spending(start, end, top, pretty):
    """Spending breakdown by category."""
    from .analysis import spending_by_category, filter_transactions
    from .output import format_spending_pretty
    import json

    data = _require_sync()
    txns = filter_transactions(
        data.transactions,
        start=_parse_date(start) if start else None,
        end=_parse_date(end) if end else None,
    )
    rows = spending_by_category(txns)[:top]

    if pretty:
        format_spending_pretty(rows)
    else:
        click.echo(json.dumps(
            [r.model_dump(mode="json") for r in rows],
            indent=2, default=str,
        ))


# --- Export ---

@cli.command()
@click.option("--format", "fmt", type=click.Choice(["json", "csv"]), default="json", help="Export format.")
@click.option("--output", "-o", "outfile", default=None, help="Output file (default: stdout).")
def export(fmt, outfile):
    """Export transactions to JSON or CSV."""
    import csv
    import io
    import json

    data = _require_sync()

    if fmt == "json":
        content = json.dumps(
            [t.model_dump(mode="json") for t in data.transactions],
            indent=2, default=str,
        )
    else:
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=[
            "date", "amount", "merchant", "category", "category_group",
            "account", "notes", "tags", "pending", "is_recurring",
        ])
        writer.writeheader()
        for t in data.transactions:
            writer.writerow({
                "date": t.date,
                "amount": t.amount,
                "merchant": t.merchant,
                "category": t.category,
                "category_group": t.category_group,
                "account": t.account,
                "notes": t.notes,
                "tags": ";".join(t.tags),
                "pending": t.pending,
                "is_recurring": t.is_recurring,
            })
        content = buf.getvalue()

    if outfile:
        with open(outfile, "w") as f:
            f.write(content)
        click.echo(f"Exported to {outfile}")
    else:
        click.echo(content)


# --- Helpers ---

def _require_sync():
    """Load local data or fail with helpful message."""
    from . import store
    data = store.load()
    if data is None:
        click.echo("No local data. Run: monarch sync")
        raise SystemExit(1)
    return data
