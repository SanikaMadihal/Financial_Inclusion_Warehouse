"""
Are the gate tests alive?  For each mart test, break the final tables in ONE specific way inside a transaction,
confirm the test now fails, then roll back.  A test that stays green on a broken table is worthless.
Run:  python tests/mutation_check.py     (writes output/mutation_check.md)
"""
import sqlite3, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from config import *
import dq
from sqlrun import render

MUT = {  # test id -> (what we break, SQL that breaks it)
 "M01": ("insert a second dim_loan row for an existing loan", "DROP INDEX IF EXISTS ix_dl; INSERT INTO dim_loan SELECT * FROM dim_loan LIMIT 1"),
 "M03": ("insert a duplicate fact_payment row", "DROP INDEX IF EXISTS ix_fp; INSERT INTO fact_payment SELECT * FROM fact_payment LIMIT 1"),
 "M04": ("point one payment at a branch_key that does not exist", "UPDATE fact_payment SET branch_key = 999 WHERE rowid = 1"),
 "M06": ("point one snapshot at a product_key that does not exist", "UPDATE fact_loan_month SET product_key = 999 WHERE rowid = 1"),
 "M07": ("make one payment negative", "UPDATE fact_payment SET amount_inr = -5 WHERE rowid = 1"),
 "M08": ("negative principal outstanding on one row", "UPDATE fact_loan_month SET principal_outstanding = -1 WHERE rowid = 1"),
 "M09": ("negative days past due on one row", "UPDATE fact_loan_month SET days_past_due = -3 WHERE rowid = 1"),
 "M10": ("re-introduce the paise problem on 5 UPI payments", "UPDATE fact_payment SET amount_inr = amount_inr*100 WHERE rowid IN (SELECT rowid FROM fact_payment WHERE channel_key=2 LIMIT 5)"),
 "M11": ("delete the KA-02 Aug-2023 snapshot rows again", f"DELETE FROM fact_loan_month WHERE date_key={MISSING_MONTH.replace('-','')} AND branch_key=(SELECT branch_key FROM dim_branch WHERE branch_code='{MISSING_BRANCH_CODE}')"),
 "M12": ("delete one mid-life snapshot row", "DELETE FROM fact_loan_month WHERE rowid = (SELECT rowid FROM fact_loan_month WHERE mob = 3 LIMIT 1)"),
 "M13": ("silently lose 10 payments", "DELETE FROM fact_payment WHERE rowid <= 10"),
 "M14": ("inflate all payments by 1%", "UPDATE fact_payment SET amount_inr = amount_inr*1.01"),
 "M15": ("corrupt DPD on 300 reported rows", "UPDATE fact_loan_month SET days_past_due = days_past_due + 7 WHERE rowid IN (SELECT rowid FROM fact_loan_month WHERE row_source='reported' AND mob > 2 LIMIT 300)"),
 "M17": ("UPI amounts back in paise from mid-2023", "UPDATE fact_payment SET amount_inr = amount_inr*100 WHERE channel_key = 2 AND date_key >= 20230701"),
 "M18": ("PAR90 larger than PAR30", "UPDATE agg_portfolio_month SET outstanding_par90 = outstanding WHERE rowid IN (SELECT rowid FROM agg_portfolio_month WHERE year_month='2024-06' LIMIT 20)"),
 "M22": ("trust table drifts from the fact table by one row", "UPDATE trust_loan_month SET rows_total = rows_total + 1 WHERE rowid = 1"),
 "M21": ("DPD in nanoseconds (the bug I had in my own generator)", "UPDATE fact_loan_month SET days_past_due = 86400000000000 WHERE rowid = 5"),
}

def main():
    con = sqlite3.connect(DB_PATH, isolation_level=None)
    con.execute("PRAGMA journal_mode=DELETE")
    tests = {t["id"]: t for t in dq.parse() if t["layer"] == "mart"}
    lines = ["# Mutation check: does each gate test actually fail on a broken table?", "",
             "| Test | Deliberate damage | Passes on real data | Fails on damaged data |", "|---|---|:-:|:-:|"]
    bad = 0
    for tid, (what, sql) in MUT.items():
        t = tests[tid]
        base = len(con.execute(render(t["sql"])).fetchall())
        con.execute("BEGIN")
        try:
            for stmt in sql.split(";"):          # execute() one by one: executescript() would COMMIT and escape the transaction
                if stmt.strip(): con.execute(stmt)
            broken = len(con.execute(render(t["sql"])).fetchall())
        finally:
            con.execute("ROLLBACK")
        ok = base == 0 and broken > 0; bad += (not ok)
        lines.append(f"| {tid} | {what} | {'yes' if base == 0 else 'NO'} | {'yes (' + str(broken) + ' rows)' if broken else 'NO'} |")
        print(f"  {tid}: base={base} broken={broken} {'ok' if ok else '<<< PROBLEM'}")
    lines += ["", f"{len(MUT) - bad} of {len(MUT)} tested gate tests are proven to fail when their table is broken."]
    (OUT_DIR / "mutation_check.md").write_text("\n".join(lines) + "\n")
    return bad

if __name__ == "__main__":
    sys.exit(1 if main() else 0)
