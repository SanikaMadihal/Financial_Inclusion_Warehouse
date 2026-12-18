"""Render the four dashboard views to PNG (docs/) from the same KPI tables the Streamlit app reads."""
import sqlite3, sys, os
import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import cm
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
from config import DB_PATH
DOCS = os.path.join(ROOT, "docs")
from cycler import cycler
from matplotlib.colors import LinearSegmentedColormap
CREAM, BLUE, BROWN, INK, SKY, TAN, SLATE = "#FAF3E3", "#1F4E79", "#8B5A2B", "#2B1D12", "#5B8DB8", "#C49A6C", "#6B7B8C"
STATE_COLORS = {"Bihar": BLUE, "Karnataka": BROWN, "Maharashtra": INK, "Odisha": SKY, "Tamil Nadu": TAN, "Uttar Pradesh": SLATE}
CHANNEL_COLORS = {"CASH": BROWN, "UPI": BLUE, "BANK_TRANSFER": INK}
TAN_BLUE = LinearSegmentedColormap.from_list("tan_blue", [TAN, BLUE])
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25,
                     "figure.facecolor": CREAM, "axes.facecolor": CREAM, "savefig.facecolor": CREAM, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": INK, "grid.color": TAN, "axes.prop_cycle": cycler(color=[BLUE, BROWN, INK, SKY, TAN])})

def main():
    con = sqlite3.connect(DB_PATH); q = lambda s: pd.read_sql(s, con)
    tl = q("SELECT SUM(rows_total) n, SUM(rows_rebuilt) rb, SUM(rows_dpd_unreconciled) un FROM trust_loan_month").iloc[0]
    tp = q("SELECT SUM(rows_raw) raw, SUM(rows_dup_removed) dup, SUM(rows_unit_fixed) uf, SUM(rows_quarantined) qr FROM trust_payment_month").iloc[0]
    loan_trust = (f"Trust label: {int(tl.n):,} loan-month rows; {int(tl.rb):,} rebuilt ({tl.rb/tl.n:.2%}), {int(tl.un):,} reported rows ({tl.un/tl.n:.2%}) with DPD not reconciling to payments.")
    pay_trust = (f"Trust label: {int(tp.raw):,} payment rows; {int(tp.dup):,} duplicates removed, {int(tp.qr):,} quarantined, {int(tp.uf):,} ({tp.uf/tp.raw:.0%}) UPI amounts divided by 100 by rule.")
    foot = lambda fig, t: fig.text(0.01, 0.005, t, fontsize=8.5, color=BROWN, ha="left", va="bottom")
    ticks = lambda ax, labels: (ax.set_xticks(range(0, len(labels), 3)), ax.set_xticklabels(labels[::3], rotation=60, ha="right"))

    # 1 portfolio health
    d = q("SELECT * FROM kpi_par_month ORDER BY year_month"); pp = q("""SELECT p.product_name, SUM(outstanding_par30)*1.0/SUM(outstanding) PAR30, SUM(outstanding_par90)*1.0/SUM(outstanding) PAR90
        FROM agg_portfolio_month a JOIN dim_product p USING(product_key) WHERE a.year_month='2024-12' GROUP BY 1 ORDER BY 2""")
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.5, 1]})
    ax[0].plot(d.year_month, d.par30 * 100, label="PAR30", lw=2); ax[0].plot(d.year_month, d.par90 * 100, label="PAR90", lw=2)
    ax[0].set_ylabel("% of outstanding principal"); ticks(ax[0], d.year_month.tolist()); ax[0].legend(frameon=False)
    rbm = q("SELECT DISTINCT year_month FROM trust_loan_month WHERE rows_rebuilt > 0").year_month.tolist()
    for m_ in rbm: ax[0].axvline(d.year_month.tolist().index(m_), color=SLATE, ls="--", lw=1); ax[0].text(d.year_month.tolist().index(m_) + .3, 0.3, "rebuilt rows", fontsize=8, color=SLATE)
    ax[0].set_title(f"Portfolio at risk   (Dec 2024: PAR30 {d.par30.iloc[-1]:.1%}, PAR90 {d.par90.iloc[-1]:.1%})", loc="left")
    y = range(len(pp)); ax[1].barh([i + .2 for i in y], pp.PAR30 * 100, .4, label="PAR30"); ax[1].barh([i - .2 for i in y], pp.PAR90 * 100, .4, label="PAR90")
    ax[1].set_yticks(list(y)); ax[1].set_yticklabels(pp.product_name); ax[1].set_title("By product, Dec 2024 (%)", loc="left"); ax[1].legend(frameon=False)
    fig.suptitle("1. Portfolio health", x=.01, ha="left", weight="bold"); fig.tight_layout(rect=(0, .04, 1, 1)); foot(fig, loan_trust); fig.savefig(f"{DOCS}/dashboard_1_portfolio_health.png", dpi=130); plt.close()

    # 2 collection efficiency, trailing 3 months
    ce = q("""SELECT state, branch_code, SUM(collected)*1.0/SUM(due) ce FROM kpi_ce_branch_month
              WHERE year_month IN ('2024-10','2024-11','2024-12') GROUP BY 1,2 ORDER BY 3""")
    fig, ax = plt.subplots(figsize=(11, 7)); cols = {k: v for k, v in STATE_COLORS.items() if k in set(ce.state)}
    ax.barh(ce.branch_code, ce.ce * 100, color=[cols[s] for s in ce.state]); ax.set_xlim(ce.ce.min() * 100 - 3, ce.ce.max() * 100 + 1)
    ax.set_xlabel("collected / due, Oct-Dec 2024 (%)"); ax.set_title("2. Collection efficiency by branch (trailing 3 months)", loc="left", weight="bold")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in cols.values()], labels=list(cols), frameon=False, loc="lower right")
    fig.tight_layout(rect=(0, .03, 1, 1)); foot(fig, loan_trust + " (branch-level: no rebuilt rows in Oct-Dec 2024)"); fig.savefig(f"{DOCS}/dashboard_2_collection_efficiency.png", dpi=130); plt.close()

    # 3 vintage: all products vs agri (where the synthetic 2023 stress sits)
    v = q("SELECT cohort_month, product_code, mob, due_cum, paid_cum FROM kpi_vintage WHERE mob <= 24")
    fig, axs = plt.subplots(1, 2, figsize=(13, 5.2), sharey=True)
    for ax, (title, sub) in zip(axs, [("All products", v), ("Agri / seasonal only", v[v.product_code == "AGRI_SEASN"])]):
        g_ = sub.groupby(["cohort_month", "mob"], as_index=False)[["due_cum", "paid_cum"]].sum(); g_["r"] = g_.paid_cum / g_.due_cum
        coh = sorted(g_.cohort_month.unique())
        for i, c in enumerate(coh):
            s_ = g_[g_.cohort_month == c]; stress = "2023-04" <= c <= "2023-07" and title.startswith("Agri")
            ax.plot(s_.mob, s_.r * 100, color=(INK if stress else TAN_BLUE(i / (len(coh) - 1))), lw=2.2 if stress else 1.1, zorder=3 if stress else 2)
        ax.set_title(title, loc="left"); ax.set_xlabel("months since disbursement"); ax.set_ylim(70, 100)
    axs[0].set_ylabel("cumulative collected / due (%)")
    axs[1].text(0.98, 0.04, "black = Apr-Jul 2023 cohorts (synthetic Kharif stress)", transform=axs[1].transAxes, ha="right", color=INK)
    fig.suptitle("3. Vintage curves - one line per disbursement month (tan = Jan 2022, blue = Dec 2024)", x=.01, ha="left", weight="bold")
    fig.tight_layout(rect=(0, .04, 1, 1)); foot(fig, loan_trust); fig.savefig(f"{DOCS}/dashboard_3_vintage_curves.png", dpi=130); plt.close()

    # 4 digital
    g = q("SELECT * FROM kpi_digital_month ORDER BY year_month"); tk = q("SELECT * FROM kpi_ticket_channel_month ORDER BY year_month")
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
    ax[0].plot(g.year_month, g.share_value * 100, lw=2, label="by value (₹)"); ax[0].plot(g.year_month, g.share_count * 100, lw=2, ls="--", label="by count")
    ticks(ax[0], g.year_month.tolist()); ax[0].set_ylabel("% of collections"); ax[0].legend(frameon=False)
    ax[0].set_title(f"Digital share (Dec 2024: {g.share_value.iloc[-1]:.1%}; YoY {g.share_value_yoy_pp.iloc[-1]*100:+.1f} pp)", loc="left")
    for ch, s in tk.groupby("channel"): ax[1].plot(s.year_month, s.avg_ticket_inr, label=ch, lw=2, color=CHANNEL_COLORS[ch])
    ticks(ax[1], sorted(tk.year_month.unique())); ax[1].set_ylabel("₹ per payment"); ax[1].legend(frameon=False); ax[1].set_title("Average payment size by channel (units normalised)", loc="left")
    fig.suptitle("4. Digital growth", x=.01, ha="left", weight="bold"); fig.tight_layout(rect=(0, .04, 1, 1)); foot(fig, pay_trust); fig.savefig(f"{DOCS}/dashboard_4_digital_growth.png", dpi=130); plt.close()
    print("  wrote 4 PNGs to docs/")

if __name__ == "__main__":
    main()
