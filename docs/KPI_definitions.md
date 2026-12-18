# KPI definitions (one page)

All KPIs are computed in `sql/kpi/10_kpi.sql` from the star schema. Every ratio is a **ratio of sums** (numerators and denominators are stored), so a branch, state or portfolio figure is never an average of averages. Money is in rupees. Reference date for the dashboard: 31 Dec 2024.

| KPI | Exact formula | Notes / choices where the brief was silent |
|---|---|---|
| **PAR30** | `SUM(principal_outstanding WHERE days_past_due > 30) / SUM(principal_outstanding)` at a month-end, over `fact_loan_month` | Denominator is **outstanding principal**, not disbursed amount, so repaid loans drop out. "More than 30", not "30 or more". No write-offs are modelled, so PAR is conservative (higher than a book that writes off at 180 days). |
| **PAR90** | same, with `days_past_due > 90` | Always <= PAR30 (gate test M18). |
| **Days past due (DPD)** | days from month-end back to the due date of the **oldest unpaid instalment**; 0 if none is overdue | Payments are applied oldest-first. Instalment *j* falls due *j* months after the disbursement month on the disbursement day. |
| **Outstanding principal** | `loan_amount x (1 - instalments_settled / tenure)` | Flat-interest loans repay principal evenly. |
| **Collection efficiency (CE)** | `SUM(amount_paid in period) / SUM(amount_due in period)` | `amount_due` = instalments falling due in the period; `amount_paid` = all cash received in the period **including arrears recovered**, so CE can exceed 100%. Period = a month or trailing N months; the dashboard default is trailing 3 months to smooth late-payment timing. |
| **Vintage curve** | for cohort *c* (disbursement month) and months-on-book *k*: `SUM(cumulative amount_paid through k) / SUM(cumulative amount_due through k)` over all loans in the cohort | *k* = 1 is the first month-end after the disbursement month. Recent cohorts stop at the cut-off; nothing is plotted as zero. Closed loans stay in the cohort (their cumulative values persist), otherwise curves would drift upward as bad loans stayed and good ones left. |
| **Digital share, by value** | `SUM(amount_inr WHERE channel <> CASH) / SUM(amount_inr)` per calendar month of the payment date | **Digital = UPI + bank transfer** (any non-cash channel, as the brief defines it). |
| **Digital share, by count** | `COUNT(payments WHERE channel <> CASH) / COUNT(payments)` | A payment that settles several instalments counts once. |
| **MoM / YoY growth of digital share** | percentage-point change `share_t - share_(t-lag)` **and** relative change `share_t / share_(t-lag) - 1`, lag = 1 or 12 months | Both are shown, labelled "pp" and "relative", because "growth" of a share is ambiguous. First YoY value is Feb 2023 (payments start Feb 2022). |
| **Average ticket by channel** | `SUM(amount_inr) / COUNT(payments)` per channel and month | **Units:** the UPI gateway sent paise from 1 Jul 2023; `cfg_unit_fix` divides those amounts by 100 in staging. Without it UPI's ticket looks ~100x too large. |

## Trust label (shown under every dashboard view and PNG)
Computed in `sql/kpi/20_trust.sql`. **Loan views:** rows rebuilt from schedule + payments (`row_source = 'rebuilt'`) and reported rows whose days-past-due differs from the value recomputed from payments. **Payment views:** duplicate rows removed, rows quarantined, and UPI gateway amounts divided by 100 by rule. Green = every row behind the view is as delivered; amber = at least one row was rebuilt, rule-corrected or removed, with the counts shown. The colour rule is my choice, not an industry standard.

## Reproducing a KPI by hand
`output/hand_check.md` recomputes Dec-2024 PAR30 from the raw files in pandas (no SQL) and walks one loan through the arithmetic.
