-- Payments: union both sources -> fix units -> drop exact duplicates -> quarantine rows that cannot be trusted.
DROP TABLE IF EXISTS stg_payments_union;
CREATE TABLE stg_payments_union AS
SELECT u.payment_id, u.loan_id, u.payment_date, u.amount AS amount_raw,
       u.amount / COALESCE(f.divisor, 1.0) AS amount_inr,
       u.channel, u.source_system, u.src_rowid
FROM (SELECT *, rowid AS src_rowid FROM raw_payments_core UNION ALL SELECT *, rowid AS src_rowid FROM raw_payments_upi_gateway) u
LEFT JOIN cfg_unit_fix f ON f.source_system = u.source_system AND u.payment_date >= f.effective_from;

DROP TABLE IF EXISTS stg_payments_dedup;
CREATE TABLE stg_payments_dedup AS
SELECT payment_id, loan_id, payment_date, amount_raw, amount_inr, channel, source_system
FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY payment_id ORDER BY source_system, src_rowid) AS rn FROM stg_payments_union)
WHERE rn = 1;

-- Quarantine reasons are checked in this order; a payment gets the first reason that applies.
DROP TABLE IF EXISTS stg_payments_checked;
CREATE TABLE stg_payments_checked AS
SELECT p.*, l.emi_amount, l.tenure_months,
  CASE WHEN l.loan_id IS NULL                        THEN 'ORPHAN_LOAN_ID'
       WHEN p.amount_inr <= 0                        THEN 'NON_POSITIVE_AMOUNT'
       WHEN p.amount_inr > 6 * l.emi_amount          THEN 'IMPLAUSIBLE_AMOUNT'   -- >6 instalments in one payment
       WHEN p.payment_date < l.disbursement_date     THEN 'BEFORE_DISBURSEMENT'
       WHEN p.payment_date > '{{AS_OF}}'             THEN 'AFTER_CUTOFF'
  END AS quarantine_reason
FROM stg_payments_dedup p LEFT JOIN stg_loans l ON l.loan_id = p.loan_id;

DROP TABLE IF EXISTS stg_payments;
CREATE TABLE stg_payments AS
SELECT payment_id, loan_id, payment_date, amount_inr, channel, source_system FROM stg_payments_checked WHERE quarantine_reason IS NULL;
CREATE UNIQUE INDEX ix_stg_pay ON stg_payments(payment_id);
CREATE INDEX ix_stg_pay_loan ON stg_payments(loan_id, payment_date);

DROP TABLE IF EXISTS quarantine_payments;
CREATE TABLE quarantine_payments AS
SELECT payment_id, loan_id, payment_date, amount_raw, amount_inr, channel, source_system, quarantine_reason
FROM stg_payments_checked WHERE quarantine_reason IS NOT NULL;

-- Row-count bookkeeping used by the reconciliation tests
DROP TABLE IF EXISTS stg_payments_log;
CREATE TABLE stg_payments_log AS
SELECT (SELECT COUNT(*) FROM stg_payments_union)   AS rows_raw,
       (SELECT COUNT(*) FROM stg_payments_union) - (SELECT COUNT(*) FROM stg_payments_dedup) AS rows_duplicates_removed,
       (SELECT COUNT(*) FROM quarantine_payments)  AS rows_quarantined,
       (SELECT COUNT(*) FROM stg_payments)         AS rows_clean;
