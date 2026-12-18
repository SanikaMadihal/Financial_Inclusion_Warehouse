"""
Synthetic microfinance data generator (all data invented).

Writes to data/raw/:
  loans.csv                  one row per loan (+ seeded duplicate / dirty-code rows)
  loan_monthly.csv           one row per loan per month-end snapshot (core-banking style)
  payments_core.csv          cash + bank-transfer payments (rupees)
  payments_upi_gateway.csv   UPI payments (rupees, but PAISE after UPI_PAISE_FROM  <- seeded)
  seeded_problems.csv        the answer key: problem id, description, affected keys

Behaviour model (why the numbers look the way they do)
  * every loan is 'ontime', 'late' or 'defaulter'. Probabilities depend on product,
    borrower segment and a per-branch risk multiplier -> repayment differs by branch/product.
  * instalments are fixed monthly EMIs (flat interest). Payments are applied oldest-first (FIFO).
  * DPD at a month-end = days since the oldest unpaid instalment fell due.
  * digital (non-cash) share of payments rises from ~15% to ~65% over the 3 years.
  * a 2023 'Kharif stress' makes AGRI loans disbursed Apr-Jul 2023 in Maharashtra/Karnataka default ~4.5x as often.
"""
import numpy as np
import pandas as pd
from config import *

rng = np.random.default_rng(SEED)

# ----------------------------------------------------------------------------- reference data
STATES = {  # state: (code, [branch names]) ; digital_offset shifts digital adoption
    "Karnataka":     ("KA", ["Bengaluru Rural", "Mysuru", "Belagavi", "Hubballi", "Kalaburagi"], +0.08),
    "Maharashtra":   ("MH", ["Pune Rural", "Nashik", "Nagpur", "Kolhapur", "Aurangabad"],        +0.06),
    "Tamil Nadu":    ("TN", ["Madurai", "Salem", "Coimbatore", "Tirunelveli", "Vellore"],        +0.05),
    "Uttar Pradesh": ("UP", ["Lucknow", "Varanasi", "Gorakhpur", "Kanpur", "Meerut"],            -0.03),
    "Bihar":         ("BR", ["Patna", "Gaya", "Muzaffarpur", "Bhagalpur", "Darbhanga"],          -0.10),
    "Odisha":        ("OD", ["Cuttack", "Sambalpur", "Berhampur", "Balasore", "Rourkela"],       -0.06),
}
branches = []
for st, (code, names, dig) in STATES.items():
    for i, nm in enumerate(names, 1):
        branches.append(dict(state=st, branch_code=f"{code}-{i:02d}", branch_name=nm, digital_offset=dig))
branches = pd.DataFrame(branches)
branches["risk_mult"] = np.exp(rng.normal(0, 0.35, len(branches)))          # per-branch risk
branches["size_w"] = rng.dirichlet(np.full(len(branches), 6.0))             # share of loans
REF_STATE = rng.bit_generator.state   # RNG state after the reference draws; lets other scripts replay the clean world exactly

PRODUCTS = {  # code: (amount range, tenures, annual rate %, base default prob, base late prob)
    "JLG_GROUP":  ((15_000, 40_000),  [12, 18, 24],  22.0, 0.040, 0.25),
    "MICRO_ENT":  ((40_000, 150_000), [12, 24, 36],  20.0, 0.055, 0.22),
    "AGRI_SEASN": ((25_000, 80_000),  [6, 12],       18.0, 0.070, 0.30),
    "CONSUMPTN":  ((8_000, 25_000),   [6, 12],       26.0, 0.090, 0.28),
}
SEGMENTS = ["Women SHG member", "First-time borrower", "Repeat borrower", "Small farmer"]
SEG_DEFAULT_MULT = {"Women SHG member": 0.8, "First-time borrower": 1.25, "Repeat borrower": 0.7, "Small farmer": 1.1}
PRODUCT_SEG_P = {
    "JLG_GROUP":  [0.70, 0.15, 0.15, 0.00],
    "MICRO_ENT":  [0.10, 0.35, 0.50, 0.05],
    "AGRI_SEASN": [0.05, 0.15, 0.20, 0.60],
    "CONSUMPTN":  [0.25, 0.40, 0.30, 0.05],
}
PRODUCT_P = [0.40, 0.25, 0.20, 0.15]

DEFAULT_SCALE = 0.6   # keeps portfolio PAR in a plausible microfinance range (no write-offs are modelled)
as_of = pd.Timestamp(AS_OF)
asof_m = np.datetime64(AS_OF, "M")

# ----------------------------------------------------------------------------- loans
def make_loans():
    n = N_LOANS
    months = pd.period_range(FIRST_DISBURSEMENT, LAST_DISBURSEMENT, freq="M")
    # disbursement volume grows over time; AGRI peaks in Jun-Jul and Oct
    growth = np.linspace(0.6, 1.4, len(months))
    prod = rng.choice(list(PRODUCTS), size=n, p=PRODUCT_P)
    w = np.tile(growth, (n, 1))
    agri_boost = np.array([1.8 if m.month in (6, 7, 10) else 1.0 for m in months])
    w = np.where((prod == "AGRI_SEASN")[:, None], w * agri_boost, w)
    w = w / w.sum(axis=1, keepdims=True)
    midx = (rng.random(n)[:, None] > w.cumsum(axis=1)).sum(axis=1)
    midx = np.minimum(midx, len(months) - 1)
    day = rng.integers(1, 29, n)                                   # day 1-28 so every month has it
    disb = (months.to_timestamp()[midx] + pd.to_timedelta(day - 1, unit="D"))

    b = rng.choice(len(branches), size=n, p=branches["size_w"].values)
    seg = np.empty(n, dtype=object)
    amt = np.zeros(n); ten = np.zeros(n, dtype=int); rate = np.zeros(n)
    p_def = np.zeros(n); p_late = np.zeros(n)
    for p, ((lo, hi), tens, r, d0, l0) in PRODUCTS.items():
        m = prod == p
        k = m.sum()
        seg[m] = rng.choice(SEGMENTS, size=k, p=PRODUCT_SEG_P[p])
        amt[m] = np.round(rng.uniform(lo, hi, k) / 1000) * 1000
        ten[m] = rng.choice(tens, size=k)
        rate[m] = r
        p_def[m] = d0
        p_late[m] = l0
    segm = np.array([SEG_DEFAULT_MULT[s] for s in seg])
    risk = branches["risk_mult"].values[b]
    p_def = p_def * DEFAULT_SCALE * risk * segm
    # 2023 Kharif stress: AGRI loans disbursed Apr-Jul 2023 in Maharashtra / Karnataka default ~4.5x
    stress = (prod == "AGRI_SEASN") & (disb >= "2023-04-01") & (disb < "2023-08-01") & \
             np.isin(branches["state"].values[b], ["Maharashtra", "Karnataka"])
    p_def = np.where(stress, p_def * 4.5, p_def)
    p_def = np.clip(p_def, 0, 0.45)
    p_late = np.clip(p_late * np.sqrt(risk), 0, 0.6)

    u = rng.random(n)
    typ = np.where(u < p_def, "defaulter", np.where(u < p_def + p_late, "late", "ontime"))
    emi = np.round(amt * (1 + rate / 100 * ten / 12) / ten)          # flat interest, whole rupees
    df = pd.DataFrame(dict(
        loan_id=[f"LN{i:07d}" for i in range(1, n + 1)],
        state=branches["state"].values[b], branch_code=branches["branch_code"].values[b],
        branch_name=branches["branch_name"].values[b],
        product_code=prod, borrower_segment=seg, disbursement_date=disb.normalize(),
        loan_amount=amt, tenure_months=ten, interest_rate_pct=rate, emi_amount=emi))
    df["_type"] = typ
    df["_dig_off"] = branches["digital_offset"].values[b]
    return df.sort_values("disbursement_date", kind="stable").reset_index(drop=True)

# ----------------------------------------------------------------------------- instalments
def make_instalments(loans):
    n = len(loans)
    ten = loans["tenure_months"].values
    li = np.repeat(np.arange(n), ten)
    start = np.cumsum(ten) - ten
    k = np.arange(len(li)) - np.repeat(start, ten) + 1               # 1..tenure
    dm = loans["disbursement_date"].values.astype("datetime64[M]")[li]
    dd = loans["disbursement_date"].dt.day.values[li]
    due = (dm + k.astype("timedelta64[M]")).astype("datetime64[D]") + (dd - 1).astype("timedelta64[D]")

    typ = loans["_type"].values[li]
    # delay in days after due date
    ontime = np.where(rng.random(len(li)) < 0.75, 0, rng.integers(1, 6, len(li)))
    late = np.where(rng.random(len(li)) < 0.15, 0, np.minimum(1 + rng.exponential(22, len(li)), 90)).astype(int)
    delay = np.where(typ == "late", late, ontime)
    # defaulters behave like 'late' payers (50%) until they stop at instalment s
    s = np.maximum(2, (ten * rng.uniform(0.15, 0.8, n)).astype(int))   # first missed instalment
    delay = np.where((typ == "defaulter") & (rng.random(len(li)) < 0.5), late, delay)
    stop = (typ == "defaulter") & (k >= s[li])
    SENT = np.datetime64("2100-01-01")
    pay = np.where(stop, SENT, due + delay.astype("timedelta64[D]"))
    ins = pd.DataFrame(dict(li=li, k=k, due=due, pay=pay))
    # payments are applied oldest-first, so instalment k cannot be settled before k-1
    ins["pay_i"] = ins["pay"].astype("datetime64[ns]").astype("int64")
    ins["pay_i"] = ins.groupby("li")["pay_i"].cummax()
    ins["pay"] = pd.to_datetime(ins["pay_i"])
    return ins

# ----------------------------------------------------------------------------- monthly snapshots
def make_loan_monthly(loans, ins):
    n = len(loans)
    ten = loans["tenure_months"].values
    amt = loans["loan_amount"].values
    emi = loans["emi_amount"].values
    dm = loans["disbursement_date"].values.astype("datetime64[M]")
    disb_day = loans["disbursement_date"].dt.day.values
    ins_pay = ins["pay"].values
    ins_li = ins["li"].values
    month_ends = pd.date_range(FIRST_DISBURSEMENT, AS_OF, freq="ME")
    out = []
    for t in month_ends:
        tm = np.datetime64(t, "M")
        mob = (tm - dm).astype(int)                                  # months since disbursement month
        live = mob >= 0
        due_cnt = np.clip(mob, 0, ten)
        paid_mask = ins_pay <= np.datetime64(t.date(), 'D')
        paid_cnt = np.bincount(ins_li[paid_mask], minlength=n)
        # DPD: oldest unpaid instalment = number (paid_cnt + 1); due date by arithmetic
        first_unpaid_due = (dm + (paid_cnt + 1).astype("timedelta64[M]")).astype("datetime64[D]") + (disb_day - 1).astype("timedelta64[D]")
        t_day = np.datetime64(t.date(), 'D')
        dpd = np.where(paid_cnt < due_cnt, (t_day - first_unpaid_due).astype('timedelta64[D]').astype(int), 0)
        # cash collected in this month (all payments with pay date in month, merged amounts)
        in_month = (ins_pay.astype("datetime64[M]") == tm)
        paid_in_month = np.bincount(ins_li[in_month], minlength=n) * emi
        amount_due = np.where((mob >= 1) & (mob <= ten), emi, 0)
        out.append(pd.DataFrame(dict(
            loan_id=loans["loan_id"].values[live], month_end=t.strftime("%Y-%m-%d"),
            instalments_due_cum=due_cnt[live], instalments_paid_cum=paid_cnt[live],
            amount_due=amount_due[live], amount_paid=paid_in_month[live],
            days_past_due=dpd[live],
            principal_outstanding=np.round(amt[live] * (1 - paid_cnt[live] / ten[live]), 2))))
    return pd.concat(out, ignore_index=True)

# ----------------------------------------------------------------------------- payments
def make_payments(loans, ins):
    p = ins[ins["pay"] <= as_of].copy()
    p["emi"] = loans["emi_amount"].values[p["li"].values]
    g = p.groupby(["li", "pay"], as_index=False).agg(n=("k", "size"), emi=("emi", "first"))
    g["amount"] = g["n"] * g["emi"]
    g["loan_id"] = loans["loan_id"].values[g["li"].values]
    g["payment_date"] = g["pay"]
    g["_dig_off"] = loans["_dig_off"].values[g["li"].values]
    g["_agri"] = (loans["product_code"].values[g["li"].values] == "AGRI_SEASN")
    # channel: digital share grows with time, differs by state, bigger tickets go digital more
    t = ((g["payment_date"].dt.year - 2022) * 12 + g["payment_date"].dt.month).values.astype(float)
    base = 0.12 + 0.55 / (1 + np.exp(-(t - 18) / 6))
    p_dig = np.clip(base + g["_dig_off"].values + 0.03 * (g["n"].values > 1), 0.03, 0.92)
    is_dig = rng.random(len(g)) < p_dig
    p_upi = np.clip(0.55 + 0.30 * (t / 36), 0, 0.9)
    upi = is_dig & (rng.random(len(g)) < p_upi)
    g["channel"] = np.where(~is_dig, "CASH", np.where(upi, "UPI", "BANK_TRANSFER"))
    g = g.sort_values(["payment_date", "loan_id"], kind="stable").reset_index(drop=True)
    g["payment_id"] = [f"PAY{i:08d}" for i in range(1, len(g) + 1)]
    g["source_system"] = np.where(g["channel"] == "UPI", "UPI_GATEWAY", "CORE_BANKING")
    return g[["payment_id", "loan_id", "payment_date", "amount", "channel", "source_system"]]

# ----------------------------------------------------------------------------- seed the problems
def seed_problems(loans, lm, pay):
    key = []
    r = np.random.default_rng(SEED + 1)

    # S3 missing month: the snapshot feed for one branch lost one month
    bl = loans.loc[loans["branch_code"] == MISSING_BRANCH_CODE, "loan_id"]
    drop = lm["loan_id"].isin(bl) & (lm["month_end"] == MISSING_MONTH)
    key.append(("S3", "Missing month", "loan_monthly",
                f"All snapshot rows for branch {MISSING_BRANCH_CODE} in {MISSING_MONTH[:7]} removed ({drop.sum()} rows)",
                [f"{MISSING_BRANCH_CODE}|{MISSING_MONTH[:7]}"]))
    lm = lm[~drop].reset_index(drop=True)

    # S4 units: UPI gateway switches to paise from UPI_PAISE_FROM
    m = (pay["source_system"] == "UPI_GATEWAY") & (pay["payment_date"] >= UPI_PAISE_FROM)
    ids4 = pay.loc[m, "payment_id"].tolist()
    pay = pay.copy(); pay["amount"] = pay["amount"].astype(float)
    pay.loc[m, "amount"] = pay.loc[m, "amount"] * 100
    key.append(("S4", "Mixed units", "payments_upi_gateway",
                f"UPI gateway amounts are in paise (x100) from {UPI_PAISE_FROM} ({len(ids4)} rows)", ids4))

    # S5 negative amounts (sign errors, no reversal flag)
    core = pay.index[(pay["source_system"] == "CORE_BANKING") & (pay["payment_date"] >= "2022-06-01")]
    pick = r.choice(core, 15, replace=False)
    pay.loc[pick, "amount"] = -pay.loc[pick, "amount"]
    key.append(("S5", "Negative amounts", "payments_core", "15 core payments with the sign flipped",
                pay.loc[pick, "payment_id"].tolist()))
    remaining = core.difference(pick)

    # S6 orphan payments: loan_id typo -> loan does not exist
    pick = r.choice(remaining, 30, replace=False)
    pay.loc[pick, "loan_id"] = [f"LN9{i:06d}" for i in r.integers(0, 999999, 30)]
    key.append(("S6", "Orphan payments", "payments_core", "30 payments pointing at non-existent loan ids",
                pay.loc[pick, "payment_id"].tolist()))
    remaining = remaining.difference(pick)

    # S7 decimal-shift outliers (x10)
    pick = r.choice(remaining, 25, replace=False)
    pay.loc[pick, "amount"] = pay.loc[pick, "amount"] * 10
    key.append(("S7", "Decimal-shift outliers", "payments_core", "25 core payments multiplied by 10",
                pay.loc[pick, "payment_id"].tolist()))

    # S1 duplicate payment rows (re-delivered batches / webhook retries): exact copies
    d = pay.sample(1500, random_state=SEED)
    key.append(("S1", "Duplicate payment rows", "payments_*", "1,500 payment rows delivered twice (identical)",
                d["payment_id"].tolist()))
    pay = pd.concat([pay, d], ignore_index=True).sample(frac=1, random_state=SEED).reset_index(drop=True)

    # S2 duplicate loan rows
    dl = loans.sample(40, random_state=SEED)
    key.append(("S2", "Duplicate loan rows", "loans", "40 loan master rows appear twice", dl["loan_id"].tolist()))
    loans = pd.concat([loans, dl], ignore_index=True).sample(frac=1, random_state=SEED).reset_index(drop=True)

    # S8 dirty branch codes (case / whitespace)
    cand = loans.index[~loans["loan_id"].isin(dl["loan_id"])]
    pick = r.choice(cand, 120, replace=False)
    loans["branch_code"] = loans["branch_code"].astype(object)
    loans.loc[pick, "branch_code"] = [(" " + c.lower() + " ") if i % 2 else c.lower()
                                      for i, c in enumerate(loans.loc[pick, "branch_code"])]
    key.append(("S8", "Dirty branch codes", "loans", "120 loans with lower-case / padded branch codes (e.g. ' ka-02 ')",
                loans.loc[pick, "loan_id"].tolist()))
    return loans, lm, pay, key

def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    loans = make_loans()
    ins = make_instalments(loans)
    lm = make_loan_monthly(loans, ins)
    pay = make_payments(loans, ins)
    print(f"clean: loans={len(loans):,} monthly rows={len(lm):,} payments={len(pay):,}")

    loans_out, lm_out, pay_out, key = seed_problems(loans, lm, pay)
    loan_cols = ["loan_id", "state", "branch_code", "branch_name", "product_code", "borrower_segment",
                 "disbursement_date", "loan_amount", "tenure_months", "interest_rate_pct", "emi_amount"]
    lo = loans_out[loan_cols].copy()
    lo["disbursement_date"] = lo["disbursement_date"].dt.strftime("%Y-%m-%d")
    lo.to_csv(RAW_DIR / "loans.csv", index=False)
    lm_out.to_csv(RAW_DIR / "loan_monthly.csv", index=False)
    po = pay_out.copy()
    po["payment_date"] = po["payment_date"].dt.strftime("%Y-%m-%d")
    po[po["source_system"] == "CORE_BANKING"].to_csv(RAW_DIR / "payments_core.csv", index=False)
    po[po["source_system"] == "UPI_GATEWAY"].to_csv(RAW_DIR / "payments_upi_gateway.csv", index=False)

    rows = [dict(problem_id=i, name=n, source=s, description=d, n_keys=len(k), key=";".join(map(str, k)))
            for i, n, s, d, k in sorted(key)]
    pd.DataFrame(rows).to_csv(RAW_DIR / "seeded_problems.csv", index=False)
    # also keep a human-readable list without the (long) key column
    pd.DataFrame(rows).drop(columns="key").to_csv(OUT_DIR / "seeded_problems_list.csv", index=False)
    print("seeded:", {r["problem_id"]: r["n_keys"] for r in rows})

if __name__ == "__main__":
    main()
