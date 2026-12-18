-- Loan x month snapshot. Builds a COMPLETE spine (every loan, every month-end from disbursement to cut-off),
-- keeps the reported snapshot where it exists and REBUILDS it from schedule + payments where it does not
-- (the missing branch-month). Recalculated values are also kept for every row so tests can compare them to the
-- reported ones (an independent cross-check of the source system).
DROP TABLE IF EXISTS stg_loan_monthly_raw;
CREATE TABLE stg_loan_monthly_raw AS SELECT * FROM raw_loan_monthly;
CREATE UNIQUE INDEX ix_slmr ON stg_loan_monthly_raw(loan_id, month_end);

DROP TABLE IF EXISTS stg_loan_month;
CREATE TABLE stg_loan_month AS
WITH spine AS (
  SELECT l.loan_id, m.month_end, m.ym_idx - l.cohort_idx AS mob,
         l.loan_amount, l.tenure_months, l.emi_amount, l.disbursement_date
  FROM stg_loans l JOIN ref_month_end m ON m.ym_idx >= l.cohort_idx),
pay AS (
  SELECT loan_id, substr(payment_date,1,7) AS ym, SUM(amount_inr) AS amt FROM stg_payments GROUP BY 1,2),
calc AS (
  SELECT s.*, COALESCE(p.amt,0) AS paid_in_month,
         SUM(COALESCE(p.amt,0)) OVER (PARTITION BY s.loan_id ORDER BY s.month_end) AS cum_paid
  FROM spine s LEFT JOIN pay p ON p.loan_id = s.loan_id AND p.ym = substr(s.month_end,1,7)),
calc2 AS (
  SELECT *, MIN(mob, tenure_months) AS due_cnt_re,
         MIN(tenure_months, CAST(ROUND(cum_paid*1.0/emi_amount, 6) AS INTEGER)) AS paid_cnt_re
  FROM calc),
calc3 AS (
  SELECT *, CASE WHEN paid_cnt_re < due_cnt_re
                 THEN CAST(julianday(month_end) - julianday(date(disbursement_date, '+'||(paid_cnt_re+1)||' months')) AS INTEGER)
                 ELSE 0 END AS dpd_re,
         ROUND(loan_amount * (1 - paid_cnt_re*1.0/tenure_months), 2) AS principal_re
  FROM calc2)
SELECT c.loan_id, c.month_end, c.mob,
       CASE WHEN r.loan_id IS NULL THEN 'rebuilt' ELSE 'reported' END AS row_source,
       COALESCE(r.amount_due,            CASE WHEN c.mob BETWEEN 1 AND c.tenure_months THEN c.emi_amount ELSE 0 END) AS amount_due,
       COALESCE(r.amount_paid,           c.paid_in_month)  AS amount_paid,
       COALESCE(r.instalments_due_cum,   c.due_cnt_re)     AS instalments_due_cum,
       COALESCE(r.instalments_paid_cum,  c.paid_cnt_re)    AS instalments_paid_cum,
       COALESCE(r.days_past_due,         c.dpd_re)         AS days_past_due,
       COALESCE(r.principal_outstanding, c.principal_re)   AS principal_outstanding,
       c.dpd_re, c.paid_cnt_re, c.principal_re
FROM calc3 c LEFT JOIN stg_loan_monthly_raw r ON r.loan_id = c.loan_id AND r.month_end = c.month_end;
CREATE UNIQUE INDEX ix_slm ON stg_loan_month(loan_id, month_end);
