-- ANGLE 2: "trust labels". For every KPI we keep a count of how much of the data behind it was NOT used exactly as delivered.
-- Loan-side: snapshot rows that were rebuilt (missing at source) and reported rows whose DPD does not reconcile to payments.
DROP TABLE IF EXISTS trust_loan_month;
CREATE TABLE trust_loan_month AS
SELECT d.year_month, f.branch_key, f.product_key,
       COUNT(*) AS rows_total,
       SUM(CASE WHEN f.row_source = 'rebuilt' THEN 1 ELSE 0 END) AS rows_rebuilt,
       SUM(CASE WHEN f.row_source = 'reported' AND f.days_past_due <> f.dpd_re THEN 1 ELSE 0 END) AS rows_dpd_unreconciled
FROM fact_loan_month f JOIN dim_date d ON d.date_key = f.date_key
GROUP BY 1,2,3;

-- Payment-side, by month of payment: duplicates removed, rows whose unit was corrected by rule, rows quarantined.
DROP TABLE IF EXISTS trust_payment_month;
CREATE TABLE trust_payment_month AS
SELECT substr(payment_date,1,7) AS year_month,
       COUNT(*) AS rows_raw,
       SUM(CASE WHEN rn > 1 THEN 1 ELSE 0 END) AS rows_dup_removed,
       SUM(CASE WHEN rn = 1 AND amount_raw <> amount_inr THEN 1 ELSE 0 END) AS rows_unit_fixed,
       SUM(CASE WHEN rn = 1 AND q = 1 THEN 1 ELSE 0 END) AS rows_quarantined
FROM (SELECT u.*, ROW_NUMBER() OVER (PARTITION BY payment_id ORDER BY source_system, src_rowid) AS rn,
             CASE WHEN u.payment_id IN (SELECT payment_id FROM quarantine_payments) THEN 1 ELSE 0 END AS q
      FROM stg_payments_union u)
GROUP BY 1;
