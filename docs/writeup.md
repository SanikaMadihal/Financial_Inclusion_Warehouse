# Write-up: Financial Inclusion Analytics Warehouse

**Problems found and missed.** I planted 8 defects and kept an answer key (duplicate payments and loans, a missing branch-month, UPI amounts in paise, negative amounts, orphan loan IDs, x10 decimal slips, dirty branch codes). A generic 20-test checklist caught 5 and **missed 3**: the missing month (no bad row to flag), the paise change (every row looks valid alone) and the decimal slips. Profiling spotted all three. I added a completeness test and a "payment <= 6 EMIs" test; the scorer now shows 8 of 8 caught and none left in the final tables. The missing month is rebuilt from schedule and payments (627 rows; collections match the true values on all 627, balances on 626; the exception is a loan whose slipped payment I quarantined).

**Grain.** `fact_loan_month` = one loan x one month-end; `fact_payment` = one payment. One table cannot serve both: PAR needs a balance per loan-month, digital share needs each payment's channel.

**What the checks taught me.** My generator first wrote DPD in nanoseconds. I noticed only because PAR30 equalled PAR90 exactly; no test of mine would have caught it, so I added M21 and a mutation check (17 of 17 gate tests fail on deliberately broken tables). Test M15 then showed 70 loans whose reported DPD disagrees with payments: 40 own a quarantined payment, the other 30 own the 30 orphan payments.

**Hand check.** Dec-2024 PAR30 is 7.62%. Raw `loan_monthly.csv` in pandas gives the same; recomputing from raw loans and payments gives 7.65%, and the 2.65 bp gap vanishes once those 70 loans are excluded.

**Trust and story.** Each dashboard view carries a trust label (rows rebuilt, corrected by rule, removed), and the top states three findings computed from the tables, e.g. Apr-Jul 2023 agri cohorts in Maharashtra and Karnataka collected about 10 pp less after 12 months.

**Limits.** Synthetic data; the 2023 stress is planted; no write-offs, so PAR runs high for short loans; the PNGs are matplotlib renders, not Streamlit screenshots.
