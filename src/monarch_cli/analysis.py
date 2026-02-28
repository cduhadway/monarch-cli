"""Analysis functions for transaction data."""

from collections import defaultdict
from datetime import date

from .models import CashflowSummary, SpendingRow, Transaction


def spending_by_category(transactions: list[Transaction]) -> list[SpendingRow]:
    """Group spending by category, sorted by total descending."""
    by_cat: dict[str, list[Transaction]] = defaultdict(list)
    for t in transactions:
        if t.amount < 0:  # expenses are negative in Monarch
            by_cat[t.category or "Uncategorized"].append(t)

    total_spending = sum(abs(t.amount) for t in transactions if t.amount < 0)
    rows = []
    for cat, txns in by_cat.items():
        total = sum(abs(t.amount) for t in txns)
        group = txns[0].category_group if txns else ""
        rows.append(SpendingRow(
            category=cat,
            group=group,
            total=round(total, 2),
            count=len(txns),
            avg=round(total / len(txns), 2),
            pct=round(total / total_spending * 100, 1) if total_spending else 0,
        ))
    rows.sort(key=lambda r: r.total, reverse=True)
    return rows


def income_by_category(transactions: list[Transaction]) -> list[SpendingRow]:
    """Group income by category, sorted by total descending."""
    by_cat: dict[str, list[Transaction]] = defaultdict(list)
    for t in transactions:
        if t.amount > 0:
            by_cat[t.category or "Uncategorized"].append(t)

    total_income = sum(t.amount for t in transactions if t.amount > 0)
    rows = []
    for cat, txns in by_cat.items():
        total = sum(t.amount for t in txns)
        group = txns[0].category_group if txns else ""
        rows.append(SpendingRow(
            category=cat,
            group=group,
            total=round(total, 2),
            count=len(txns),
            avg=round(total / len(txns), 2),
            pct=round(total / total_income * 100, 1) if total_income else 0,
        ))
    rows.sort(key=lambda r: r.total, reverse=True)
    return rows


def cashflow(transactions: list[Transaction], period: str = "") -> CashflowSummary:
    """Compute cashflow summary."""
    income = sum(t.amount for t in transactions if t.amount > 0)
    expenses = abs(sum(t.amount for t in transactions if t.amount < 0))
    savings = income - expenses
    savings_rate = (savings / income * 100) if income > 0 else 0

    return CashflowSummary(
        period=period,
        income=round(income, 2),
        expenses=round(expenses, 2),
        savings=round(savings, 2),
        savings_rate=round(savings_rate, 1),
        top_expenses=spending_by_category(transactions)[:10],
        top_income=income_by_category(transactions)[:5],
    )


def filter_transactions(
    transactions: list[Transaction],
    *,
    start: date | None = None,
    end: date | None = None,
    category: str | None = None,
    account: str | None = None,
    search: str | None = None,
    min_amount: float | None = None,
    max_amount: float | None = None,
) -> list[Transaction]:
    """Filter transactions by various criteria."""
    result = transactions
    if start:
        result = [t for t in result if t.date >= start]
    if end:
        result = [t for t in result if t.date <= end]
    if category:
        cat_lower = category.lower()
        result = [t for t in result if cat_lower in t.category.lower()]
    if account:
        acct_lower = account.lower()
        result = [t for t in result if acct_lower in t.account.lower()]
    if search:
        s = search.lower()
        result = [t for t in result if s in t.merchant.lower() or s in t.original_name.lower() or s in t.notes.lower()]
    if min_amount is not None:
        result = [t for t in result if abs(t.amount) >= min_amount]
    if max_amount is not None:
        result = [t for t in result if abs(t.amount) <= max_amount]
    return result
