# Hand check: portfolio PAR30 at 2024-12-31

**Number checked:** PAR30 on the 'Portfolio health' view for December 2024 (= outstanding principal of loans more than 30 days past due / total outstanding principal).

| Source | PAR30 | How |
|---|--:|---|
| Dashboard (`kpi_par_month`) | **7.6192%** | SQL marts |
| Method A: raw `loan_monthly.csv` in pandas | **7.6192%** | sum(principal where DPD>30) / sum(principal) on the 2024-12-31 rows |
| Method B: raw loans + raw payments only, recomputed from scratch in pandas | **7.6457%** | re-apply payments oldest-first, recompute DPD and balance for all 52,000 loans |

- Dashboard vs A: difference 0.0000 basis points -> **exact match**.
- Dashboard vs B: difference 2.65 basis points. B disagrees with the reported snapshot on **70 loans** (the loans whose payments were quarantined or booked on non-existent loan IDs; same 70 the gate test M15 counts).
- Excluding those 70 loans from both: A = 7.6131%, B = 7.6131% -> difference 0.0000 basis points.

## One loan by hand: LN0014060

Loan 70,000, 12 instalments of 6,883, disbursed 2024-04-15.
At 2024-12-31 8 instalments have fallen due (min(months on book, tenure)). Payments received to date: 2 payments totalling 13,766 = 2.00 instalments.
So 2 instalments are settled; instalment #3 is the oldest unpaid, due 2024-07-15.
DPD = 2024-12-31 - that date = **169 days**. Outstanding principal = 70,000 x (1 - 2/12) = **58,333**.
Dashboard fact table says: DPD 169, outstanding 58,333.

## Bonus: is the rebuilt missing month right? (possible only because the data is synthetic)

Branch KA-02, 2023-08: 627 snapshot rows were rebuilt from the loan schedule and payments. Compared with the true values the generator had before the row was deleted:

| column | rows identical | of |
|---|--:|--:|
| amount_paid | 627 | 627 |
| days_past_due | 626 | 627 |
| principal_outstanding | 626 | 627 |
