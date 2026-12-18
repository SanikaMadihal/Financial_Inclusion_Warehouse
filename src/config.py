"""Shared settings. Everything is invented data; change SEED to get a different (but reproducible) world."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "warehouse.db"
OUT_DIR = ROOT / "output"

SEED = 42
N_LOANS = 52_000
FIRST_DISBURSEMENT = "2022-01-01"
LAST_DISBURSEMENT = "2024-12-31"
AS_OF = "2024-12-31"            # data cut-off (last month-end snapshot)

# Seeded-problem parameters (kept here so generator, staging and docs agree)
UPI_PAISE_FROM = "2023-07-01"   # UPI gateway starts sending paise from this date
MISSING_BRANCH_CODE = "KA-02"
MISSING_MONTH = "2023-08-31"
