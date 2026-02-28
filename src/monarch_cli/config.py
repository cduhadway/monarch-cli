"""Configuration and paths."""

from pathlib import Path

# Directories
CONFIG_DIR = Path.home() / ".config" / "monarch-cli"
DATA_DIR = CONFIG_DIR / "data"
SESSION_FILE = CONFIG_DIR / "session.json"

# Sync defaults
DEFAULT_TRANSACTION_DAYS = 90
