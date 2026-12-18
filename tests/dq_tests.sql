-- ============================================================================================
-- DATA-QUALITY TESTS.  Each test is a query that returns the OFFENDING rows (column bad_key).
-- A test PASSES when it returns zero rows.
--   layer=raw   : run on raw_* tables BEFORE cleaning. Failures are expected and are LOGGED (detective tests).
--   layer=mart  : run on final tables AFTER cleaning.  Failures STOP the pipeline (gate=1).
--   version=v1  : the generic checklist (uniqueness, nulls, ranges, referential integrity, valid values).
--   version=v2  : raw-layer tests ADDED after the first scorecard (output/scorecard_v1.md) showed what v1 missed.
-- bad_key is a payment_id, loan_id, or 'BRANCH|YYYY-MM' so results can be scored against the answer key.
-- ============================================================================================

-- ------------------------------------------------------------------ RAW LAYER, v1 (generic)
-- @test id=R01 layer=raw gate=0 version=v1 desc="loans: loan_id is unique"
SELECT loan_id AS bad_key FROM raw_loans GROUP BY loan_id HAVING COUNT(*) > 1;

-- @test id=R02 layer=raw gate=0 version=v1 desc="loans: no nulls in key columns"
SELECT loan_id AS bad_key FROM raw_loans
WHERE loan_id IS NULL OR branch_code IS NULL OR product_code IS NULL OR disbursement_date IS NULL
   OR loan_amount IS NULL OR tenure_months IS NULL OR emi_amount IS NULL;

-- @test id=R03 layer=raw gate=0 version=v1 desc="loans: amount, tenure and EMI are positive"
SELECT loan_id AS bad_key FROM raw_loans WHERE loan_amount <= 0 OR tenure_months <= 0 OR emi_amount <= 0;

-- @test id=R04 layer=raw gate=0 version=v1 desc="loans: disbursement date inside expected window"
SELECT loan_id AS bad_key FROM raw_loans WHERE disbursement_date < '{{FIRST_DATE}}' OR disbursement_date > '{{LAST_DISB}}';

-- @test id=R05 layer=raw gate=0 version=v1 desc="loans: branch_code has the form XX-NN (upper case, no spaces)"
SELECT loan_id AS bad_key FROM raw_loans WHERE branch_code NOT GLOB '[A-Z][A-Z]-[0-9][0-9]';

-- @test id=R06 layer=raw gate=0 version=v1 desc="payments: payment_id is unique (both sources)"
SELECT payment_id AS bad_key FROM (SELECT payment_id FROM raw_payments_core UNION ALL SELECT payment_id FROM raw_payments_upi_gateway)
GROUP BY payment_id HAVING COUNT(*) > 1;

-- @test id=R07 layer=raw gate=0 version=v1 desc="payments: amount is positive"
SELECT payment_id AS bad_key FROM raw_payments_core WHERE amount <= 0
UNION ALL SELECT payment_id FROM raw_payments_upi_gateway WHERE amount <= 0;

-- @test id=R08 layer=raw gate=0 version=v1 desc="payments: loan_id exists in loans (referential integrity)"
SELECT payment_id AS bad_key FROM raw_payments_core WHERE loan_id NOT IN (SELECT loan_id FROM raw_loans)
UNION ALL SELECT payment_id FROM raw_payments_upi_gateway WHERE loan_id NOT IN (SELECT loan_id FROM raw_loans);

-- @test id=R09 layer=raw gate=0 version=v1 desc="payments: channel is one of CASH / UPI / BANK_TRANSFER"
SELECT payment_id AS bad_key FROM raw_payments_core WHERE channel NOT IN ('CASH','UPI','BANK_TRANSFER')
UNION ALL SELECT payment_id FROM raw_payments_upi_gateway WHERE channel NOT IN ('CASH','UPI','BANK_TRANSFER');

-- @test id=R10 layer=raw gate=0 version=v1 desc="payments: date inside the data window"
SELECT payment_id AS bad_key FROM raw_payments_core WHERE payment_date < '{{FIRST_DATE}}' OR payment_date > '{{AS_OF}}'
UNION ALL SELECT payment_id FROM raw_payments_upi_gateway WHERE payment_date < '{{FIRST_DATE}}' OR payment_date > '{{AS_OF}}';

-- @test id=R11 layer=raw gate=0 version=v1 desc="payments: not dated before the loan was disbursed"
SELECT p.payment_id AS bad_key FROM (SELECT payment_id, loan_id, payment_date FROM raw_payments_core
                                      UNION ALL SELECT payment_id, loan_id, payment_date FROM raw_payments_upi_gateway) p
JOIN (SELECT DISTINCT loan_id, disbursement_date FROM raw_loans) l ON l.loan_id = p.loan_id
WHERE p.payment_date < l.disbursement_date;

-- @test id=R12 layer=raw gate=0 version=v1 desc="payments: no nulls in key columns"
SELECT COALESCE(payment_id,'(null id)') AS bad_key FROM raw_payments_core WHERE payment_id IS NULL OR loan_id IS NULL OR payment_date IS NULL OR amount IS NULL
UNION ALL SELECT COALESCE(payment_id,'(null id)') FROM raw_payments_upi_gateway WHERE payment_id IS NULL OR loan_id IS NULL OR payment_date IS NULL OR amount IS NULL;

-- @test id=R13 layer=raw gate=0 version=v1 desc="payments: UPI only arrives via the gateway, cash/bank only via core"
SELECT payment_id AS bad_key FROM raw_payments_core WHERE channel = 'UPI'
UNION ALL SELECT payment_id FROM raw_payments_upi_gateway WHERE channel <> 'UPI';

-- @test id=R14 layer=raw gate=0 version=v1 desc="loan_monthly: (loan_id, month_end) is unique"
SELECT loan_id||'|'||month_end AS bad_key FROM raw_loan_monthly GROUP BY loan_id, month_end HAVING COUNT(*) > 1;

-- @test id=R15 layer=raw gate=0 version=v1 desc="loan_monthly: instalments paid never exceed instalments due"
SELECT loan_id||'|'||month_end AS bad_key FROM raw_loan_monthly WHERE instalments_paid_cum > instalments_due_cum;

-- @test id=R16 layer=raw gate=0 version=v1 desc="loan_monthly: days past due is not negative"
SELECT loan_id||'|'||month_end AS bad_key FROM raw_loan_monthly WHERE days_past_due < 0;

-- @test id=R17 layer=raw gate=0 version=v1 desc="loan_monthly: principal outstanding between 0 and loan amount"
SELECT m.loan_id||'|'||m.month_end AS bad_key FROM raw_loan_monthly m JOIN (SELECT DISTINCT loan_id, loan_amount FROM raw_loans) l ON l.loan_id = m.loan_id
WHERE m.principal_outstanding < 0 OR m.principal_outstanding > l.loan_amount;

-- @test id=R18 layer=raw gate=0 version=v1 desc="loan_monthly: loan_id exists in loans"
SELECT DISTINCT loan_id AS bad_key FROM raw_loan_monthly WHERE loan_id NOT IN (SELECT loan_id FROM raw_loans);

-- @test id=R19 layer=raw gate=0 version=v1 desc="loan_monthly: due and paid amounts are not negative"
SELECT loan_id||'|'||month_end AS bad_key FROM raw_loan_monthly WHERE amount_due < 0 OR amount_paid < 0;

-- @test id=R20 layer=raw gate=0 version=v1 desc="loan_monthly: month_end really is a month-end"
SELECT DISTINCT month_end AS bad_key FROM raw_loan_monthly WHERE month_end <> date(month_end,'start of month','+1 month','-1 day');

-- ------------------------------------------------------------------ RAW LAYER, v2 (added after scorecard v1 + profiling)
-- @test id=R21 layer=raw gate=0 version=v2 desc="loan_monthly: every branch has snapshot rows for every month since its first loan (completeness)"
WITH br AS (SELECT UPPER(TRIM(branch_code)) AS branch, MIN(substr(disbursement_date,1,7)) AS fm FROM raw_loans GROUP BY 1),
exp AS (SELECT br.branch, m.d AS month_end FROM br JOIN (WITH RECURSIVE mm(d) AS (SELECT '2022-01-31' UNION ALL SELECT date(d,'start of month','+2 months','-1 day') FROM mm WHERE d < '{{AS_OF}}') SELECT d FROM mm) m
        ON substr(m.d,1,7) >= br.fm),
got AS (SELECT DISTINCT UPPER(TRIM(l.branch_code)) AS branch, m.month_end FROM raw_loan_monthly m JOIN (SELECT DISTINCT loan_id, branch_code FROM raw_loans) l ON l.loan_id=m.loan_id)
SELECT e.branch||'|'||substr(e.month_end,1,7) AS bad_key FROM exp e LEFT JOIN got g ON g.branch=e.branch AND g.month_end=e.month_end WHERE g.branch IS NULL;

-- @test id=R22 layer=raw gate=0 version=v2 desc="payments: no payment above 6 EMIs of its loan or above the loan's total repayable (profiling showed real payments max out at 4 EMIs)"
SELECT p.payment_id AS bad_key FROM (SELECT payment_id, loan_id, amount FROM raw_payments_core UNION ALL SELECT payment_id, loan_id, amount FROM raw_payments_upi_gateway) p
JOIN (SELECT DISTINCT loan_id, emi_amount, tenure_months FROM raw_loans) l ON l.loan_id = p.loan_id
WHERE p.amount > 6*l.emi_amount OR p.amount > l.emi_amount*l.tenure_months;

-- ------------------------------------------------------------------ MART LAYER (gate = pipeline fails if any of these fail)
-- @test id=M01 layer=mart gate=1 version=v1 desc="dim_loan: loan_id unique"
SELECT loan_id AS bad_key FROM dim_loan GROUP BY loan_id HAVING COUNT(*) > 1;

-- @test id=M02 layer=mart gate=1 version=v1 desc="dim_branch: branch_code unique and exactly 30 branches"
SELECT branch_code AS bad_key FROM dim_branch GROUP BY branch_code HAVING COUNT(*) > 1
UNION ALL SELECT 'branch count = ' || COUNT(*) FROM dim_branch HAVING COUNT(*) <> 30;

-- @test id=M03 layer=mart gate=1 version=v1 desc="fact_payment: grain - payment_id unique"
SELECT payment_id AS bad_key FROM fact_payment GROUP BY payment_id HAVING COUNT(*) > 1;

-- @test id=M04 layer=mart gate=1 version=v1 desc="fact_payment: every foreign key resolves to a dimension row"
SELECT f.payment_id AS bad_key FROM fact_payment f
LEFT JOIN dim_date d ON d.date_key=f.date_key LEFT JOIN dim_branch b ON b.branch_key=f.branch_key
LEFT JOIN dim_product p ON p.product_key=f.product_key LEFT JOIN dim_segment s ON s.segment_key=f.segment_key
LEFT JOIN dim_channel c ON c.channel_key=f.channel_key LEFT JOIN dim_loan l ON l.loan_id=f.loan_id
WHERE d.date_key IS NULL OR b.branch_key IS NULL OR p.product_key IS NULL OR s.segment_key IS NULL OR c.channel_key IS NULL OR l.loan_id IS NULL;

-- @test id=M05 layer=mart gate=1 version=v1 desc="fact_loan_month: grain - (loan_id, date_key) unique"
SELECT loan_id||'|'||date_key AS bad_key FROM fact_loan_month GROUP BY loan_id, date_key HAVING COUNT(*) > 1;

-- @test id=M06 layer=mart gate=1 version=v1 desc="fact_loan_month: every foreign key resolves to a dimension row"
SELECT f.loan_id||'|'||f.date_key AS bad_key FROM fact_loan_month f
LEFT JOIN dim_date d ON d.date_key=f.date_key LEFT JOIN dim_branch b ON b.branch_key=f.branch_key
LEFT JOIN dim_product p ON p.product_key=f.product_key LEFT JOIN dim_segment s ON s.segment_key=f.segment_key
LEFT JOIN dim_loan l ON l.loan_id=f.loan_id
WHERE d.date_key IS NULL OR b.branch_key IS NULL OR p.product_key IS NULL OR s.segment_key IS NULL OR l.loan_id IS NULL;

-- @test id=M07 layer=mart gate=1 version=v1 desc="fact_payment: amount is positive"
SELECT payment_id AS bad_key FROM fact_payment WHERE amount_inr <= 0;

-- @test id=M08 layer=mart gate=1 version=v1 desc="fact_loan_month: principal outstanding between 0 and loan amount"
SELECT f.loan_id||'|'||f.date_key AS bad_key FROM fact_loan_month f JOIN dim_loan l ON l.loan_id=f.loan_id
WHERE f.principal_outstanding < 0 OR f.principal_outstanding > l.loan_amount;

-- @test id=M09 layer=mart gate=1 version=v1 desc="fact_loan_month: paid <= due, DPD >= 0"
SELECT loan_id||'|'||date_key AS bad_key FROM fact_loan_month WHERE instalments_paid_cum > instalments_due_cum OR days_past_due < 0;

-- @test id=M10 layer=mart gate=1 version=v1 desc="fact_payment: no payment above 6 EMIs or above the loan's total repayable (unit / decimal check)"
SELECT f.payment_id AS bad_key FROM fact_payment f JOIN dim_loan l ON l.loan_id=f.loan_id
WHERE f.amount_inr > 6*l.emi_amount OR f.amount_inr > l.total_repayable;

-- @test id=M11 layer=mart gate=1 version=v1 desc="fact_loan_month: no branch x month is missing (completeness)"
WITH first_m AS (SELECT b.branch_key, MIN(d.year_month) AS fm FROM fact_loan_month f JOIN dim_branch b ON b.branch_key=f.branch_key JOIN dim_date d ON d.date_key=f.date_key GROUP BY 1),
exp AS (SELECT bm.branch_key, bm.fm, m.month_end FROM first_m bm JOIN ref_month_end m ON substr(m.month_end,1,7) >= bm.fm)
SELECT b.branch_code||'|'||substr(e.month_end,1,7) AS bad_key FROM exp e JOIN dim_branch b ON b.branch_key=e.branch_key
LEFT JOIN (SELECT DISTINCT branch_key, date_key FROM fact_loan_month) f ON f.branch_key=e.branch_key AND f.date_key=CAST(REPLACE(e.month_end,'-','') AS INTEGER)
WHERE f.branch_key IS NULL;

-- @test id=M12 layer=mart gate=1 version=v1 desc="fact_loan_month: no gaps inside any loan's history (rows = months on book + 1)"
SELECT loan_id AS bad_key FROM fact_loan_month GROUP BY loan_id HAVING COUNT(*) <> MAX(mob) + 1;

-- @test id=M13 layer=mart gate=1 version=v1 desc="reconciliation: raw payment rows = clean + duplicates removed + quarantined; fact_payment = clean"
SELECT 'row counts do not reconcile' AS bad_key FROM stg_payments_log l
WHERE l.rows_raw <> l.rows_clean + l.rows_duplicates_removed + l.rows_quarantined
   OR (SELECT COUNT(*) FROM fact_payment) <> l.rows_clean;

-- @test id=M14 layer=mart gate=1 version=v1 desc="reconciliation: total rupees in fact_payment vs fact_loan_month.amount_paid within 0.1%"
SELECT 'diff ' || ROUND(ABS(a.p - b.m)*100.0/b.m, 4) || '%' AS bad_key
FROM (SELECT SUM(amount_inr) p FROM fact_payment) a, (SELECT SUM(amount_paid) m FROM fact_loan_month) b
WHERE ABS(a.p - b.m)*1.0/b.m > 0.001;

-- @test id=M15 layer=mart gate=1 version=v1 desc="recompute: loans whose reported DPD disagrees with DPD recomputed from payments <= quarantined payments"
SELECT 'loans with DPD mismatch = ' || n || ' > quarantined payments = ' || q AS bad_key
FROM (SELECT COUNT(DISTINCT loan_id) n FROM fact_loan_month WHERE row_source='reported' AND days_past_due <> dpd_re) a,
     (SELECT COUNT(*) q FROM quarantine_payments) b WHERE a.n > b.q;

-- @test id=M16 layer=mart gate=1 version=v1 desc="kpi_digital_month: shares in [0,1] and no month missing between first and last"
SELECT year_month AS bad_key FROM kpi_digital_month WHERE share_value NOT BETWEEN 0 AND 1 OR share_count NOT BETWEEN 0 AND 1
UNION ALL SELECT 'missing months' FROM (SELECT COUNT(*) n, MIN(year_month) a, MAX(year_month) b FROM kpi_digital_month)
WHERE n <> (CAST(substr(b,1,4) AS INT)*12+CAST(substr(b,6,2) AS INT)) - (CAST(substr(a,1,4) AS INT)*12+CAST(substr(a,6,2) AS INT)) + 1;

-- @test id=M17 layer=mart gate=1 version=v1 desc="kpi_ticket_channel_month: monthly avg ticket per channel never swings more than 3x (unit check)"
SELECT channel AS bad_key FROM kpi_ticket_channel_month GROUP BY channel HAVING MAX(avg_ticket_inr) > 3*MIN(avg_ticket_inr);

-- @test id=M18 layer=mart gate=1 version=v1 desc="kpi_par_month: 0 <= PAR90 <= PAR30 <= 1"
SELECT year_month AS bad_key FROM kpi_par_month WHERE par30 < 0 OR par30 > 1 OR par90 < 0 OR par90 > par30;

-- @test id=M19 layer=mart gate=1 version=v1 desc="rebuilt snapshot rows are under 0.5% of all rows (rebuild is the exception, not the rule)"
SELECT 'rebuilt share ' || ROUND(100.0*SUM(row_source='rebuilt')/COUNT(*),3) || '%' AS bad_key FROM fact_loan_month
HAVING 1.0*SUM(row_source='rebuilt')/COUNT(*) > 0.005;

-- @test id=M20 layer=mart gate=1 version=v1 desc="kpi_ce_branch_month: collection efficiency between 0 and 1.5 for every branch-month"
SELECT branch_code||'|'||year_month AS bad_key FROM kpi_ce_branch_month WHERE due > 0 AND (collection_efficiency < 0 OR collection_efficiency > 1.5);

-- @test id=M21 layer=mart gate=1 version=v1 desc="fact_loan_month: days past due cannot exceed days since disbursement (catches unit bugs in DPD)"
SELECT f.loan_id||'|'||f.date_key AS bad_key FROM fact_loan_month f JOIN dim_loan l ON l.loan_id=f.loan_id
JOIN dim_date d ON d.date_key=f.date_key WHERE f.days_past_due > julianday(d.date) - julianday(l.disbursement_date);

-- @test id=M22 layer=mart gate=1 version=v1 desc="trust tables reconcile: rows, rebuilt rows, raw/duplicate/quarantined payment counts match the facts and the staging log"
SELECT 'loan trust rows' AS bad_key WHERE (SELECT SUM(rows_total) FROM trust_loan_month) <> (SELECT COUNT(*) FROM fact_loan_month)
UNION ALL SELECT 'rebuilt rows' WHERE (SELECT SUM(rows_rebuilt) FROM trust_loan_month) <> (SELECT COUNT(*) FROM fact_loan_month WHERE row_source='rebuilt')
UNION ALL SELECT 'payment raw rows' WHERE (SELECT SUM(rows_raw) FROM trust_payment_month) <> (SELECT rows_raw FROM stg_payments_log)
UNION ALL SELECT 'duplicates removed' WHERE (SELECT SUM(rows_dup_removed) FROM trust_payment_month) <> (SELECT rows_duplicates_removed FROM stg_payments_log)
UNION ALL SELECT 'quarantined' WHERE (SELECT SUM(rows_quarantined) FROM trust_payment_month) <> (SELECT rows_quarantined FROM stg_payments_log);
