"""Draws docs/schema.png (star schema with grains)."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(15.5, 10.4)); ax.set_xlim(0, 160); ax.set_ylim(0, 112); ax.axis("off")
FACT, DIM = "#1f4e79", "#dfe9f3"

def box(x, y, w, h, title, rows, fact=False, grain=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1", fc=("#eaf1f8" if fact else "white"), ec=FACT, lw=2 if fact else 1.2, zorder=2))
    ax.add_patch(FancyBboxPatch((x, y + h - 4.2), w, 4.2, boxstyle="round,pad=0.3,rounding_size=1", fc=(FACT if fact else DIM), ec=FACT, lw=1.2, zorder=3))
    ax.text(x + w / 2, y + h - 2.1, title, ha="center", va="center", weight="bold", color=("white" if fact else FACT), fontsize=11, zorder=4)
    yy = y + h - 6.6
    if grain:
        ax.text(x + 1.2, yy, "GRAIN: " + grain, fontsize=9.2, weight="bold", color="#b03a2e", va="center", zorder=4); yy -= 3.6
    for r in rows:
        key = r.startswith("*") or r.startswith("#")
        ax.text(x + 1.2, yy, r.lstrip("*#"), fontsize=8.8, va="center", family="monospace", weight=("bold" if key else "normal"), zorder=4); yy -= 2.7

def link(a, b, label=""):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-", color="#555", lw=1.2), zorder=1)

# dimensions: top row, bottom row, right
box(28, 84, 34, 19, "dim_date", ["*date_key  (YYYYMMDD)", "date", "year, quarter, month", "year_month", "is_month_end"])
box(78, 84, 34, 15, "dim_branch", ["*branch_key", "branch_code  (30)", "branch_name", "state  (6)"])
box(8, 3, 32, 18, "dim_product", ["*product_key", "product_code  (4)", "product_name"])
box(46, 3, 30, 18, "dim_segment", ["*segment_key", "segment_name  (4)"])
box(82, 3, 40, 22, "dim_loan", ["*loan_id", "disbursement_date, cohort_month", "loan_amount, tenure_months", "emi_amount, total_repayable"])
box(126, 44, 32, 18, "dim_channel", ["*channel_key", "channel (CASH/UPI/BANK)", "is_digital"])
# facts
box(22, 28, 40, 46, "fact_loan_month", ["#loan_id  (degenerate)", "date_key  (month-end)", "branch_key", "product_key", "segment_key", "mob", "amount_due, amount_paid", "amount_due_cum / paid_cum", "instalments_due/paid_cum", "principal_outstanding", "days_past_due", "row_source (reported/rebuilt)"],
    fact=True, grain="one loan x one month-end")
box(78, 28, 40, 46, "fact_payment", ["#payment_id", "loan_id  (degenerate)", "date_key  (payment date)", "branch_key", "product_key", "segment_key", "channel_key", "amount_inr  (normalised)", "is_digital"], fact=True, grain="one payment transaction")
# links (all run through empty space between rows)
for a_, b_ in [((40, 84), (38, 74.3)), ((40, 84), (92, 74.3)), ((92, 84), (50, 74.3)), ((92, 84), (104, 74.3)),
               ((22, 21), (30, 27.7)), ((22, 21), (86, 27.7)), ((61, 21), (46, 27.7)), ((61, 21), (100, 27.7)),
               ((97, 25), (56, 27.7)), ((97, 25), (110, 27.7)), ((126, 53), (118.3, 53))]:
    link(a_, b_)
ax.text(80, 109, "Star schema: two fact tables, four shared dimensions, plus dim_channel and dim_loan", ha="center", fontsize=13, weight="bold", color=FACT)
ax.text(80, 0, "Both facts share date, branch, product and segment keys, so loan-health and collection KPIs slice the same way. Cohort and EMI live in dim_loan; channel only applies to payments.", ha="center", fontsize=8.8, color="#444")
fig.savefig("docs/schema.png", dpi=130, bbox_inches="tight"); print("ok")
