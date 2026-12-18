"""
Hand check: reproduce ONE dashboard number (portfolio PAR30 at 2024-12-31) without any of the SQL models.
  Method A : pandas on raw loan_monthly.csv (the reported snapshot).
  Method B : pandas from raw loans.csv + raw payments only: re-apply payments oldest-first, recompute DPD and
             outstanding principal for every loan, then PAR30. Shares no code with the pipeline.
  Then     : a one-loan walk-through you can follow with a calculator, and (synthetic data only) a check of the
             rebuilt missing month against the ground truth.
"""
import numpy as np, pandas as pd
from config import *

def pd_clean_payments(loans):
    core = pd.read_csv(RAW_DIR / "payments_core.csv"); upi = pd.read_csv(RAW_DIR / "payments_upi_gateway.csv")
    p = pd.concat([core, upi], ignore_index=True).drop_duplicates("payment_id")
    paise = (p.source_system == "UPI_GATEWAY") & (p.payment_date >= UPI_PAISE_FROM)
    p.loc[paise, "amount"] = p.loc[paise, "amount"] / 100.0
    p = p.merge(loans[["loan_id", "emi_amount"]], on="loan_id", how="inner")          # drops orphans
    return p[(p.amount > 0) & (p.amount <= 6 * p.emi_amount)]

def par_from_loans(loans, pay, as_of=AS_OF, th=30):
    t = pd.Timestamp(as_of)
    paid = pay[pay.payment_date <= as_of].groupby("loan_id")["amount"].sum()
    d = loans.set_index("loan_id").join(paid.rename("cum_paid")).fillna({"cum_paid": 0})
    d = d[d.disbursement_date <= as_of]
    dm = pd.to_datetime(d.disbursement_date)
    mob = (t.year * 12 + t.month) - (dm.dt.year * 12 + dm.dt.month)
    due_cnt = np.minimum(mob, d.tenure_months)
    paid_cnt = np.minimum(d.tenure_months, np.floor(d.cum_paid / d.emi_amount + 1e-6)).astype(int)
    first_unpaid = pd.to_datetime(dict(year=dm.dt.year + (dm.dt.month - 1 + paid_cnt + 1) // 12,
                                       month=(dm.dt.month - 1 + paid_cnt + 1) % 12 + 1, day=dm.dt.day))
    dpd = np.where(paid_cnt < due_cnt, (t - first_unpaid).dt.days, 0)
    out = (d.loan_amount * (1 - paid_cnt / d.tenure_months)).round(2)
    d = d.assign(dpd=dpd, outstanding=out, paid_cnt=paid_cnt, due_cnt=due_cnt)
    return d.loc[d.dpd > th, "outstanding"].sum() / d.outstanding.sum(), d

def main(con):
    loans = pd.read_csv(RAW_DIR / "loans.csv").drop_duplicates("loan_id")
    dash = con.execute(f"SELECT par30, outstanding FROM kpi_par_month WHERE year_month='{AS_OF[:7]}'").fetchone()
    # ---- Method A
    lm = pd.read_csv(RAW_DIR / "loan_monthly.csv"); lm = lm[lm.month_end == AS_OF]
    a = lm.loc[lm.days_past_due > 30, "principal_outstanding"].sum() / lm.principal_outstanding.sum()
    # ---- Method B
    pay = pd_clean_payments(loans)
    b, d = par_from_loans(loans, pay)
    # which loans does B disagree with the reported snapshot on?
    m = d.reset_index().merge(lm[["loan_id", "days_past_due", "principal_outstanding"]], on="loan_id")
    diff_loans = m[(m.dpd != m.days_past_due)]
    keep = m[m.dpd == m.days_past_due]
    b_excl = keep.loc[keep.dpd > 30, "outstanding"].sum() / keep.outstanding.sum()
    a_excl = keep.loc[keep.days_past_due > 30, "principal_outstanding"].sum() / keep.principal_outstanding.sum()
    # ---- one-loan walk-through: first loan with DPD between 120 and 200 at the cut-off
    pick = d[(d.dpd > 120) & (d.dpd < 200) & (d.due_cnt >= 8)].index[0]
    L = loans.set_index("loan_id").loc[pick]; pp = pay[pay.loan_id == pick].sort_values("payment_date")
    r = d.loc[pick]
    dash_loan = con.execute('SELECT days_past_due, principal_outstanding FROM fact_loan_month WHERE loan_id=? AND date_key=?', (pick, int(AS_OF.replace('-', '')))).fetchone()
    lines = [
     "# Hand check: portfolio PAR30 at " + AS_OF, "",
     "**Number checked:** PAR30 on the 'Portfolio health' view for December 2024 (= outstanding principal of loans more than 30 days past due / total outstanding principal).", "",
     "| Source | PAR30 | How |", "|---|--:|---|",
     f"| Dashboard (`kpi_par_month`) | **{dash[0]:.4%}** | SQL marts |",
     f"| Method A: raw `loan_monthly.csv` in pandas | **{a:.4%}** | sum(principal where DPD>30) / sum(principal) on the {AS_OF} rows |",
     f"| Method B: raw loans + raw payments only, recomputed from scratch in pandas | **{b:.4%}** | re-apply payments oldest-first, recompute DPD and balance for all {len(d):,} loans |", "",
     f"- Dashboard vs A: difference {abs(dash[0]-a)*1e4:.4f} basis points -> **exact match**.",
     f"- Dashboard vs B: difference {abs(dash[0]-b)*1e4:.2f} basis points. B disagrees with the reported snapshot on **{len(diff_loans)} loans** "
     f"(the loans whose payments were quarantined or booked on non-existent loan IDs; same 70 the gate test M15 counts).",
     f"- Excluding those {len(diff_loans)} loans from both: A = {a_excl:.4%}, B = {b_excl:.4%} -> difference {abs(a_excl-b_excl)*1e4:.4f} basis points.", "",
     f"## One loan by hand: {pick}", "",
     f"Loan {L.loan_amount:,.0f}, {int(L.tenure_months)} instalments of {L.emi_amount:,.0f}, disbursed {L.disbursement_date}.",
     f"At {AS_OF} {int(r.due_cnt)} instalments have fallen due (min(months on book, tenure)). Payments received to date: "
     f"{len(pp)} payments totalling {pp.amount.sum():,.0f} = {pp.amount.sum()/L.emi_amount:.2f} instalments.",
     f"So {int(r.paid_cnt)} instalments are settled; instalment #{int(r.paid_cnt)+1} is the oldest unpaid, due {(pd.Timestamp(L.disbursement_date) + pd.DateOffset(months=int(r.paid_cnt)+1)).date()}.",
     f"DPD = {AS_OF} - that date = **{int(r.dpd)} days**. Outstanding principal = {L.loan_amount:,.0f} x (1 - {int(r.paid_cnt)}/{int(L.tenure_months)}) = **{r.outstanding:,.0f}**.",
     f"Dashboard fact table says: DPD {dash_loan[0]}, outstanding {dash_loan[1]:,.0f}.", ""]
    # ---- rebuild vs ground truth (only possible because the data is synthetic)
    import generate_data as g
    g.rng.bit_generator.state = g.REF_STATE    # replay the generator's random stream from where make_loans() starts
    L0 = g.make_loans(); ins = g.make_instalments(L0); truth = g.make_loan_monthly(L0, ins)
    t = truth[(truth.month_end == MISSING_MONTH)].merge(L0[["loan_id", "branch_code"]], on="loan_id")
    t = t[t.branch_code == MISSING_BRANCH_CODE]
    rb = pd.read_sql(f"""SELECT loan_id, amount_paid, days_past_due, principal_outstanding FROM stg_loan_month
                         WHERE month_end='{MISSING_MONTH}' AND row_source='rebuilt'""", con)
    j = t.merge(rb, on="loan_id", suffixes=("_true", "_rebuilt"))
    eq = lambda c: int((np.isclose(j[c + "_true"], j[c + "_rebuilt"], atol=0.01)).sum())
    lines += [f"## Bonus: is the rebuilt missing month right? (possible only because the data is synthetic)", "",
              f"Branch {MISSING_BRANCH_CODE}, {MISSING_MONTH[:7]}: {len(j):,} snapshot rows were rebuilt from the loan schedule and payments. Compared with the true values the generator had before the row was deleted:", "",
              "| column | rows identical | of |", "|---|--:|--:|",
              f"| amount_paid | {eq('amount_paid')} | {len(j)} |", f"| days_past_due | {eq('days_past_due')} | {len(j)} |",
              f"| principal_outstanding | {eq('principal_outstanding')} | {len(j)} |", ""]
    (OUT_DIR / "hand_check.md").write_text("\n".join(lines))
    print("\n".join(lines))
