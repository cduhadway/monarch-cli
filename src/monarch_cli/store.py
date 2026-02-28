"""Local data store — JSON files for offline analysis."""

import json
from datetime import datetime

from .config import DATA_DIR
from .models import Account, SyncResult, Transaction

ACCOUNTS_FILE = DATA_DIR / "accounts.json"
TRANSACTIONS_FILE = DATA_DIR / "transactions.json"
META_FILE = DATA_DIR / "meta.json"


def _ensure_dirs():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def save(accounts: list[Account], transactions: list[Transaction], days: int):
    """Save synced data to local JSON files."""
    _ensure_dirs()
    now = datetime.now().isoformat()

    ACCOUNTS_FILE.write_text(json.dumps(
        [a.model_dump(mode="json") for a in accounts], indent=2, default=str
    ))
    TRANSACTIONS_FILE.write_text(json.dumps(
        [t.model_dump(mode="json") for t in transactions], indent=2, default=str
    ))
    META_FILE.write_text(json.dumps({
        "synced_at": now,
        "days": days,
        "account_count": len(accounts),
        "transaction_count": len(transactions),
    }, indent=2))


def load() -> SyncResult | None:
    """Load previously synced data."""
    if not TRANSACTIONS_FILE.exists():
        return None

    accounts = [Account(**a) for a in json.loads(ACCOUNTS_FILE.read_text())]
    transactions = [Transaction(**t) for t in json.loads(TRANSACTIONS_FILE.read_text())]
    meta = json.loads(META_FILE.read_text())

    return SyncResult(
        accounts=accounts,
        transactions=transactions,
        synced_at=meta["synced_at"],
        days=meta["days"],
    )


def last_sync() -> str | None:
    """Return last sync timestamp, or None."""
    if not META_FILE.exists():
        return None
    meta = json.loads(META_FILE.read_text())
    return meta.get("synced_at")
