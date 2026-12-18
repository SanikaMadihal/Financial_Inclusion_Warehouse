-- One row per loan. Fixes: duplicate rows (keep first), branch code case/whitespace.
DROP TABLE IF EXISTS stg_loans;
CREATE TABLE stg_loans AS
SELECT loan_id, state, UPPER(TRIM(branch_code)) AS branch_code, branch_name, product_code, borrower_segment,
       disbursement_date, loan_amount, tenure_months, interest_rate_pct, emi_amount,
       strftime('%Y-%m', disbursement_date) AS cohort_month,
       CAST(substr(disbursement_date,1,4) AS INTEGER)*12 + CAST(substr(disbursement_date,6,2) AS INTEGER) AS cohort_idx
FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY loan_id ORDER BY rowid) AS rn FROM raw_loans)
WHERE rn = 1;
CREATE UNIQUE INDEX ix_stg_loans ON stg_loans(loan_id);
