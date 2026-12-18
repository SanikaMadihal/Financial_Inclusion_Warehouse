"""Load the raw CSVs into SQLite exactly as delivered (no cleaning). One raw_* table per file."""
import pandas as pd, sqlite3
from config import *

FILES = {"raw_loans": "loans.csv", "raw_loan_monthly": "loan_monthly.csv",
         "raw_payments_core": "payments_core.csv", "raw_payments_upi_gateway": "payments_upi_gateway.csv"}
INDEXES = ["CREATE INDEX ix_rl ON raw_loans(loan_id)",
           "CREATE INDEX ix_rlm ON raw_loan_monthly(loan_id, month_end)",
           "CREATE INDEX ix_rpc ON raw_payments_core(loan_id)", "CREATE INDEX ix_rpc2 ON raw_payments_core(payment_id)",
           "CREATE INDEX ix_rpu ON raw_payments_upi_gateway(loan_id)", "CREATE INDEX ix_rpu2 ON raw_payments_upi_gateway(payment_id)"]

def main(con):
    for tbl, f in FILES.items():
        con.execute(f"DROP TABLE IF EXISTS {tbl}")
        n = 0
        for chunk in pd.read_csv(RAW_DIR / f, chunksize=200_000):
            chunk.to_sql(tbl, con, if_exists="append", index=False); n += len(chunk)
        print(f"  loaded {tbl:<26} {n:>9,} rows")
    for ix in INDEXES:
        con.execute(ix.replace("CREATE INDEX", "CREATE INDEX IF NOT EXISTS"))
    con.commit()
