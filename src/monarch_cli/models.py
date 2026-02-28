"""Data models."""

from datetime import date, datetime
from pydantic import BaseModel


class Account(BaseModel):
    id: str
    name: str
    institution: str = ""
    type: str = ""
    subtype: str = ""
    balance: float = 0.0
    updated_at: str = ""
    include_in_net_worth: bool = True


class Transaction(BaseModel):
    id: str
    date: date
    amount: float
    merchant: str = ""
    original_name: str = ""
    category: str = ""
    category_group: str = ""
    account: str = ""
    account_id: str = ""
    notes: str = ""
    tags: list[str] = []
    pending: bool = False
    is_recurring: bool = False


class SyncResult(BaseModel):
    accounts: list[Account]
    transactions: list[Transaction]
    synced_at: str
    days: int


class SpendingRow(BaseModel):
    category: str
    group: str = ""
    total: float
    count: int
    avg: float = 0.0
    pct: float = 0.0


class CashflowSummary(BaseModel):
    period: str
    income: float
    expenses: float
    savings: float
    savings_rate: float
    top_expenses: list[SpendingRow]
    top_income: list[SpendingRow]
