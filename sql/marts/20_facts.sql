-- GRAIN fact_loan_month : one row per loan per month-end snapshot (loan_id is a degenerate dimension).
-- GRAIN fact_payment    : one row per payment transaction (payment_id).
DROP TABLE IF EXISTS fact_loan_month;
CREATE TABLE fact_loan_month AS
SELECT s.loan_id, CAST(REPLACE(s.month_end,'-','') AS INTEGER) AS date_key,
       b.branch_key, p.product_key, g.segment_key, s.mob,
       s.amount_due, s.amount_paid,
       SUM(s.amount_due)  OVER (PARTITION BY s.loan_id ORDER BY s.month_end) AS amount_due_cum,
       SUM(s.amount_paid) OVER (PARTITION BY s.loan_id ORDER BY s.month_end) AS amount_paid_cum,
       s.instalments_due_cum, s.instalments_paid_cum, s.principal_outstanding, s.days_past_due, s.row_source,
       s.dpd_re, s.paid_cnt_re
FROM stg_loan_month s
JOIN stg_loans l    ON l.loan_id = s.loan_id
JOIN dim_branch b   ON b.branch_code = l.branch_code
JOIN dim_product p  ON p.product_code = l.product_code
JOIN dim_segment g  ON g.segment_name = l.borrower_segment;
CREATE UNIQUE INDEX ix_flm ON fact_loan_month(loan_id, date_key);
CREATE INDEX ix_flm2 ON fact_loan_month(date_key, branch_key, product_key);

DROP TABLE IF EXISTS fact_payment;
CREATE TABLE fact_payment AS
SELECT y.payment_id, y.loan_id, CAST(REPLACE(y.payment_date,'-','') AS INTEGER) AS date_key,
       b.branch_key, p.product_key, g.segment_key, c.channel_key, y.amount_inr, c.is_digital
FROM stg_payments y
JOIN stg_loans l    ON l.loan_id = y.loan_id
JOIN dim_branch b   ON b.branch_code = l.branch_code
JOIN dim_product p  ON p.product_code = l.product_code
JOIN dim_segment g  ON g.segment_name = l.borrower_segment
JOIN dim_channel c  ON c.channel = y.channel;
CREATE UNIQUE INDEX ix_fp ON fact_payment(payment_id);
CREATE INDEX ix_fp2 ON fact_payment(date_key, channel_key);
