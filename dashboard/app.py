"""
Financial-inclusion dashboard (synthetic data).   Run:  streamlit run dashboard/app.py
Every number comes from the KPI tables/views built by sql/kpi/10_kpi.sql, so a definition lives in exactly one place.
Sidebar filters apply to views 1-2 only; views 3-4 are portfolio-wide (they read the KPI tables directly).
"""
import sqlite3
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st

# Palette: cream page (set in .streamlit/config.toml), blue / brown / black series colours
BLUE, BROWN, INK, SKY, TAN, SLATE = "#1F4E79", "#8B5A2B", "#2B1D12", "#5B8DB8", "#C49A6C", "#6B7B8C"
STATE_COLORS = {"Bihar": BLUE, "Karnataka": BROWN, "Maharashtra": INK, "Odisha": SKY, "Tamil Nadu": TAN, "Uttar Pradesh": SLATE}
CHANNEL_COLORS = {"CASH": BROWN, "UPI": BLUE, "BANK_TRANSFER": INK}
def scale(mapping): return alt.Scale(domain=list(mapping), range=list(mapping.values()))

DB = Path(__file__).resolve().parents[1] / "data" / "warehouse.db"
st.set_page_config(page_title="Financial inclusion dashboard", layout="wide")

@st.cache_data
def q(sql, params=()):
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try: return pd.read_sql(sql, con, params=params)
    finally: con.close()

def in_clause(vals): return "(" + ",".join("?" * len(vals)) + ")"

states = q("SELECT DISTINCT state FROM dim_branch ORDER BY 1").state.tolist()
products = q("SELECT product_code, product_name FROM dim_product ORDER BY 1")
st.title("Microfinance portfolio dashboard")
st.caption("All data is synthetic. Cut-off 31 Dec 2024. Definitions: docs/KPI_definitions.md")

with st.sidebar:
    st.header("Filters (views 1-2)")
    sel_states = st.multiselect("State", states, default=states)
    sel_prod = st.multiselect("Product", products.product_code.tolist(), default=products.product_code.tolist(),
                              format_func=lambda c: products.set_index("product_code").product_name[c])
if not sel_states or not sel_prod:
    st.warning("Select at least one state and one product."); st.stop()
P = tuple(sel_states) + tuple(sel_prod)
WHERE = f"b.state IN {in_clause(sel_states)} AND p.product_code IN {in_clause(sel_prod)}"

def badge(n, rebuilt, unrec=None, extra=""):
    """Trust label. Green = every row behind the view is exactly as delivered; amber = some rows were rebuilt / not reconciled."""
    n, rebuilt = int(n or 0), int(rebuilt or 0); unrec = None if unrec is None else int(unrec or 0)
    if rebuilt == 0 and not unrec:
        st.success(f"Trust label: all {n:,} rows behind this view are as reported" + (" and reconcile to payments." if unrec is not None else ".") + f" {extra}")
    else:
        bits = [f"{rebuilt:,} rows rebuilt from schedule + payments ({rebuilt/n:.2%})"]
        if unrec: bits.append(f"{unrec:,} reported rows ({unrec/n:.2%}) whose days-past-due does not reconcile to payments")
        st.warning(f"Trust label: {n:,} rows behind this view; " + "; ".join(bits) + f". {extra}")

ins = q("SELECT headline, detail FROM kpi_insights")
st.subheader("What the data says")
for col, (h, d_) in zip(st.columns(len(ins)), ins.itertuples(index=False)):
    col.markdown(f"**{h}**"); col.caption(d_)

t1, t2, t3, t4 = st.tabs(["1. Portfolio health", "2. Collection efficiency", "3. Vintage curves", "4. Digital growth"])

# ---------------------------------------------------------------- 1. portfolio health
with t1:
    d = q(f"""SELECT a.year_month, SUM(outstanding) outstanding, SUM(outstanding_par30) o30, SUM(outstanding_par90) o90,
                     SUM(active_loans) active_loans
              FROM agg_portfolio_month a JOIN dim_branch b USING(branch_key) JOIN dim_product p USING(product_key)
              WHERE {WHERE} GROUP BY 1 ORDER BY 1""", P)
    d["PAR30"] = d.o30 / d.outstanding; d["PAR90"] = d.o90 / d.outstanding
    last, prev = d.iloc[-1], d.iloc[-2]
    c = st.columns(4)
    c[0].metric("PAR30", f"{last.PAR30:.1%}", f"{(last.PAR30-prev.PAR30)*100:+.1f} pp vs prior month", delta_color="inverse")
    c[1].metric("PAR90", f"{last.PAR90:.1%}", f"{(last.PAR90-prev.PAR90)*100:+.1f} pp vs prior month", delta_color="inverse")
    c[2].metric("Outstanding principal", f"₹{last.outstanding/1e7:,.1f} cr")
    c[3].metric("Active loans", f"{int(last.active_loans):,}")
    tr = q(f"""SELECT t.year_month, SUM(rows_total) n, SUM(rows_rebuilt) rb, SUM(rows_dpd_unreconciled) un
               FROM trust_loan_month t JOIN dim_branch b USING(branch_key) JOIN dim_product p USING(product_key) WHERE {WHERE} GROUP BY 1""", P)
    badge(tr.n.sum(), tr.rb.sum(), tr.un.sum(), "Dashed line = a month containing rebuilt rows." if tr.rb.sum() else "")
    m = d.melt("year_month", ["PAR30", "PAR90"], var_name="measure", value_name="share")
    rebuilt_months = tr[tr.rb > 0][["year_month"]]
    marks = alt.Chart(rebuilt_months).mark_rule(strokeDash=[4, 4], color=SLATE).encode(x="year_month:O") if len(rebuilt_months) else alt.Chart(pd.DataFrame({"year_month": []})).mark_rule().encode(x="year_month:O")
    st.altair_chart(marks + alt.Chart(m).mark_line(point=True).encode(
        x=alt.X("year_month:O", title=None, axis=alt.Axis(labelAngle=-60, labelOverlap=True)),
        y=alt.Y("share:Q", axis=alt.Axis(format="%"), title="share of outstanding principal"),
        color=alt.Color("measure:N", title=None, scale=scale({"PAR30": BLUE, "PAR90": BROWN})), tooltip=["year_month", "measure", alt.Tooltip("share:Q", format=".2%")]
    ).properties(height=320), width="stretch")
    pp = q(f"""SELECT p.product_name, SUM(outstanding_par30)*1.0/SUM(outstanding) PAR30, SUM(outstanding_par90)*1.0/SUM(outstanding) PAR90
               FROM agg_portfolio_month a JOIN dim_branch b USING(branch_key) JOIN dim_product p USING(product_key)
               WHERE a.year_month = '2024-12' AND {WHERE} GROUP BY 1 ORDER BY 2 DESC""", P)
    st.subheader("By product, Dec 2024")
    st.dataframe(pp.style.format({"PAR30": "{:.1%}", "PAR90": "{:.1%}"}), hide_index=True, width="stretch")

# ---------------------------------------------------------------- 2. collection efficiency
with t2:
    n = st.select_slider("Window (trailing months to Dec 2024)", [1, 3, 6, 12], value=3)
    months = q("SELECT DISTINCT year_month FROM kpi_ce_branch_month ORDER BY 1 DESC LIMIT ?", (n,)).year_month.tolist()
    ce = q(f"""SELECT state, branch_code, branch_name, SUM(collected) collected, SUM(due) due FROM kpi_ce_branch_month
               WHERE year_month IN {in_clause(months)} AND state IN {in_clause(sel_states)} GROUP BY 1,2,3""", tuple(months) + tuple(sel_states))
    ce["CE"] = ce.collected / ce.due
    trb = q(f"""SELECT br.branch_code, SUM(t.rows_total) n, SUM(t.rows_rebuilt) rb FROM trust_loan_month t JOIN dim_branch br USING(branch_key)
                WHERE t.year_month IN {in_clause(months)} AND br.state IN {in_clause(sel_states)} GROUP BY 1""", tuple(months) + tuple(sel_states))
    ce = ce.merge(trb[["branch_code", "rb"]].rename(columns={"rb": "rebuilt_rows"}), on="branch_code", how="left")
    badge(trb.n.sum(), trb.rb.sum(), None, "Branches with rebuilt rows show them in the tooltip.")
    st.caption("CE = collected / due in the window. Collections include arrears recovered, so a branch can exceed 100%. Filter 'Product' does not apply here.")
    stt = ce.groupby("state").agg(collected=("collected", "sum"), due=("due", "sum")).assign(CE=lambda x: x.collected / x.due).reset_index()
    cols = st.columns([1, 2])
    cols[0].subheader("By state")
    cols[0].dataframe(stt[["state", "CE"]].sort_values("CE").style.format({"CE": "{:.1%}"}), hide_index=True, width="stretch")
    cols[1].subheader("By branch")
    cols[1].altair_chart(alt.Chart(ce).mark_bar().encode(
        y=alt.Y("branch_code:N", sort="x", title=None), x=alt.X("CE:Q", axis=alt.Axis(format="%"), scale=alt.Scale(zero=False)),
        color=alt.Color("state:N", scale=scale(STATE_COLORS)), tooltip=["state", "branch_name", alt.Tooltip("CE:Q", format=".1%"), "rebuilt_rows"]
    ).properties(height=max(300, 18 * len(ce))), width="stretch")

# ---------------------------------------------------------------- 3. vintage
with t3:
    prod_v = st.selectbox("Product", ["All products"] + products.product_code.tolist(),
                          format_func=lambda c: c if c == "All products" else products.set_index("product_code").product_name[c])
    v = q("SELECT cohort_month, product_code, mob, loans, due_cum, paid_cum FROM kpi_vintage WHERE mob <= 24")
    if prod_v != "All products": v = v[v.product_code == prod_v]
    v = v.groupby(["cohort_month", "mob"], as_index=False).agg(loans=("loans", "sum"), due=("due_cum", "sum"), paid=("paid_cum", "sum"))
    v["collected_to_due"] = v.paid / v.due
    v["cohort_idx"] = v.cohort_month.rank(method="dense")
    tv = q("SELECT SUM(rows_total) n, SUM(rows_rebuilt) rb FROM trust_loan_month t JOIN dim_product p USING(product_key)"
           + ("" if prod_v == "All products" else " WHERE p.product_code = ?"), () if prod_v == "All products" else (prod_v,))
    badge(tv.n[0], tv.rb[0], None, "Rebuilt rows sit in the Aug 2023 snapshot of one branch.")
    st.caption("Each line is one disbursement-month cohort: cumulative collected / cumulative due by months on book. "
               "Recent cohorts simply stop at the cut-off (no zeros are plotted). Colour runs from tan (oldest cohort) to blue (newest). "
               "Try 'Agri / seasonal' to see the synthetic 2023 Kharif-stress cohorts (Apr-Jul 2023) sit below the rest.")
    st.altair_chart(alt.Chart(v).mark_line().encode(
        x=alt.X("mob:Q", title="months since disbursement"),
        y=alt.Y("collected_to_due:Q", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0.7, 1.0]), title="cumulative collected / due"),
        color=alt.Color("cohort_idx:Q", scale=alt.Scale(range=[TAN, BLUE]), legend=None),
        tooltip=["cohort_month", "mob", "loans", alt.Tooltip("collected_to_due:Q", format=".1%")]
    ).properties(height=420), width="stretch")

# ---------------------------------------------------------------- 4. digital growth
with t4:
    g = q("SELECT * FROM kpi_digital_month ORDER BY year_month")
    tp = q("SELECT SUM(rows_raw) raw, SUM(rows_dup_removed) dup, SUM(rows_unit_fixed) uf, SUM(rows_quarantined) qr FROM trust_payment_month").iloc[0]
    tl = q("SELECT rows_raw, rows_unit_fixed FROM trust_payment_month WHERE year_month='2024-12'").iloc[0]
    st.warning(f"Trust label: of {int(tp.raw):,} payment rows delivered, {int(tp.dup):,} duplicates were removed and {int(tp.qr):,} quarantined. "
               f"{int(tp.uf):,} UPI gateway amounts ({tp.uf/tp.raw:.0%}) were divided by 100 by rule (paise from Jul 2023); in Dec 2024 that rule touches "
               f"{tl.rows_unit_fixed/tl.rows_raw:.0%} of rows, so the ticket-size chart depends on it.")
    last = g.iloc[-1]
    c = st.columns(4)
    c[0].metric("Digital share, by value", f"{last.share_value:.1%}")
    c[1].metric("Digital share, by count", f"{last.share_count:.1%}")
    c[2].metric("YoY change (value share)", f"{last.share_value_yoy_pp*100:+.1f} pp", f"{last.share_value_yoy_rel:+.0%} relative", delta_color="off")
    c[3].metric("MoM change (value share)", f"{last.share_value_mom_pp*100:+.1f} pp", f"{last.share_value_mom_rel:+.1%} relative", delta_color="off")
    s = g.melt("year_month", ["share_value", "share_count"], var_name="measure", value_name="share").replace(
        {"share_value": "by value (₹)", "share_count": "by count"})
    st.altair_chart(alt.Chart(s).mark_line(point=True).encode(
        x=alt.X("year_month:O", title=None, axis=alt.Axis(labelAngle=-60)), y=alt.Y("share:Q", axis=alt.Axis(format="%")),
        color=alt.Color("measure:N", title=None, scale=scale({"by value (₹)": BLUE, "by count": BROWN}))).properties(height=300), width="stretch")
    tk = q("SELECT year_month, channel, avg_ticket_inr FROM kpi_ticket_channel_month ORDER BY 1")
    st.subheader("Average payment size by channel (₹, after unit normalisation)")
    st.altair_chart(alt.Chart(tk).mark_line().encode(
        x=alt.X("year_month:O", title=None, axis=alt.Axis(labelAngle=-60)), y=alt.Y("avg_ticket_inr:Q", title="₹ per payment"),
        color=alt.Color("channel:N", scale=scale(CHANNEL_COLORS))).properties(height=260), width="stretch")
    with st.expander("What this chart looked like before the unit fix"):
        raw = q("""SELECT substr(payment_date,1,7) year_month, channel, AVG(amount_raw) avg_ticket_raw
                   FROM stg_payments_dedup WHERE amount_raw > 0 GROUP BY 1,2 ORDER BY 1""")
        st.altair_chart(alt.Chart(raw).mark_line().encode(x=alt.X("year_month:O", title=None, axis=alt.Axis(labelAngle=-60)),
            y=alt.Y("avg_ticket_raw:Q", scale=alt.Scale(type="log"), title="₹ per payment (log scale, as delivered)"),
            color=alt.Color("channel:N", scale=scale(CHANNEL_COLORS))).properties(height=240), width="stretch")
        st.caption("From July 2023 the UPI gateway sent paise. Unfixed, UPI would look like a ~100x jump in ticket size overnight.")
    st.subheader("Growth table (last 12 months)")
    show = g.tail(12)[["year_month", "share_value", "share_value_mom_pp", "share_value_mom_rel", "share_value_yoy_pp", "share_value_yoy_rel", "share_count"]].copy()
    st.dataframe(show.style.format({"share_value": "{:.1%}", "share_count": "{:.1%}", "share_value_mom_pp": "{:+.2%}", "share_value_mom_rel": "{:+.1%}",
                                    "share_value_yoy_pp": "{:+.2%}", "share_value_yoy_rel": "{:+.1%}"}), hide_index=True, width="stretch")
