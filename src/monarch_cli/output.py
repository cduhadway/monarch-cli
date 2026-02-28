"""Output formatting: JSON and Rich tables."""

import json

from rich.console import Console
from rich.table import Table

from .models import Account, CashflowSummary, SpendingRow, Transaction


console = Console()


def format_transactions_json(transactions: list[Transaction]) -> str:
    """Format transactions as JSON."""
    return json.dumps(
        [t.model_dump(mode="json") for t in transactions],
        indent=2, default=str,
    )


def format_transactions_pretty(transactions: list[Transaction]) -> None:
    """Print transactions as a Rich table."""
    table = Table(show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Date", width=10)
    table.add_column("Amount", justify="right", width=10)
    table.add_column("Merchant", width=24)
    table.add_column("Category", width=18)
    table.add_column("Account", width=18)

    for i, t in enumerate(transactions, 1):
        amt_style = "red" if t.amount < 0 else "green"
        table.add_row(
            str(i),
            str(t.date),
            f"[{amt_style}]{t.amount:,.2f}[/{amt_style}]",
            t.merchant[:24],
            t.category[:18],
            t.account[:18],
        )

    console.print(table)
    console.print(f"\n[bold]{len(transactions)}[/bold] transactions")


def format_accounts_pretty(accounts: list[Account]) -> None:
    """Print accounts as a Rich table."""
    table = Table(show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Name", width=24)
    table.add_column("Institution", width=20)
    table.add_column("Type", width=14)
    table.add_column("Balance", justify="right", width=12)

    total = 0.0
    for i, a in enumerate(accounts, 1):
        bal_style = "red" if a.balance < 0 else "green"
        table.add_row(
            str(i),
            a.name[:24],
            a.institution[:20],
            a.type[:14],
            f"[{bal_style}]{a.balance:,.2f}[/{bal_style}]",
        )
        if a.include_in_net_worth:
            total += a.balance

    console.print(table)
    console.print(f"\n[bold]Net worth:[/bold] {total:,.2f}")


def format_accounts_json(accounts: list[Account]) -> str:
    """Format accounts as JSON."""
    return json.dumps(
        [a.model_dump(mode="json") for a in accounts],
        indent=2, default=str,
    )


def format_spending_pretty(rows: list[SpendingRow], title: str = "Spending by Category") -> None:
    """Print spending breakdown as a Rich table."""
    table = Table(title=title, show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Category", width=22)
    table.add_column("Group", width=16)
    table.add_column("Total", justify="right", width=10)
    table.add_column("Count", justify="right", width=6)
    table.add_column("Avg", justify="right", width=10)
    table.add_column("%", justify="right", width=6)

    for i, r in enumerate(rows, 1):
        table.add_row(
            str(i),
            r.category[:22],
            r.group[:16],
            f"{r.total:,.2f}",
            str(r.count),
            f"{r.avg:,.2f}",
            f"{r.pct:.1f}%",
        )

    console.print(table)


def format_cashflow_pretty(cf: CashflowSummary) -> None:
    """Print cashflow summary."""
    if cf.period:
        console.print(f"\n[bold]Cashflow: {cf.period}[/bold]")

    console.print(f"  [green]Income:[/green]       {cf.income:>10,.2f}")
    console.print(f"  [red]Expenses:[/red]     {cf.expenses:>10,.2f}")
    console.print(f"  [bold]Savings:[/bold]      {cf.savings:>10,.2f}")
    console.print(f"  [bold]Savings rate:[/bold] {cf.savings_rate:>9.1f}%")

    if cf.top_expenses:
        console.print()
        format_spending_pretty(cf.top_expenses, "Top Expenses")

    if cf.top_income:
        console.print()
        format_spending_pretty(cf.top_income, "Income Sources")


def format_cashflow_json(cf: CashflowSummary) -> str:
    """Format cashflow as JSON."""
    return json.dumps(cf.model_dump(mode="json"), indent=2, default=str)
