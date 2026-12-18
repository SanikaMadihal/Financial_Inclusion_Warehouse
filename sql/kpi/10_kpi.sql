-- KPI layer. Aggregates keep NUMERATORS and DENOMINATORS so ratios are always ratio-of-sums (never average-of-ratios).
DROP TABLE IF EXISTS agg_portfolio_month;
CREATE TABLE agg_portfolio_month AS
SELECT d.year_month, f.date_key, f.branch_key, f.product_key,
       SUM(f.principal_outstanding)                                                    AS outstanding,
       SUM(CASE WHEN f.days_past_due > 30 THEN f.principal_outstanding ELSE 0 END)     AS outstanding_par30,
       SUM(CASE WHEN f.days_past_due > 90 THEN f.principal_outstanding ELSE 0 END)     AS outstanding_par90,
       SUM(f.amount_due) AS amount_due, SUM(f.amount_paid) AS amount_paid,
       SUM(CASE WHEN f.principal_outstanding > 0 THEN 1 ELSE 0 END) AS active_loans
FROM fact_loan_month f JOIN dim_date d ON d.date_key = f.date_key
GROUP BY 1,2,3,4;
CREATE INDEX ix_apm ON agg_portfolio_month(year_month, branch_key);

-- PAR30 / PAR90 = outstanding principal of loans with DPD > 30 (or > 90) / total outstanding principal, at month-end
DROP VIEW IF EXISTS kpi_par_month;
CREATE VIEW kpi_par_month AS
SELECT year_month, SUM(outstanding) AS outstanding,
       SUM(outstanding_par30)*1.0/SUM(outstanding) AS par30,
       SUM(outstanding_par90)*1.0/SUM(outstanding) AS par90
FROM agg_portfolio_month GROUP BY year_month;

-- Collection efficiency = amount collected in the period / amount falling due in the period (arrears recoveries included)
DROP VIEW IF EXISTS kpi_ce_branch_month;
CREATE VIEW kpi_ce_branch_month AS
SELECT a.year_month, b.state, b.branch_code, b.branch_name,
       SUM(a.amount_paid) AS collected, SUM(a.amount_due) AS due,
       SUM(a.amount_paid)*1.0/NULLIF(SUM(a.amount_due),0) AS collection_efficiency
FROM agg_portfolio_month a JOIN dim_branch b ON b.branch_key = a.branch_key
GROUP BY a.year_month, b.state, b.branch_code, b.branch_name;

-- Vintage: for each disbursement-month cohort, product and months-on-book k:  cumulative collected / cumulative due
-- (numerators and denominators kept, so any product selection is a ratio of sums)
DROP TABLE IF EXISTS kpi_vintage;
CREATE TABLE kpi_vintage AS
SELECT l.cohort_month, p.product_code, f.mob, COUNT(*) AS loans, SUM(f.amount_due_cum) AS due_cum, SUM(f.amount_paid_cum) AS paid_cum,
       SUM(f.amount_paid_cum)*1.0/SUM(f.amount_due_cum) AS collected_to_due
FROM fact_loan_month f JOIN dim_loan l ON l.loan_id = f.loan_id JOIN dim_product p ON p.product_key = f.product_key
WHERE f.mob >= 1
GROUP BY l.cohort_month, p.product_code, f.mob;

-- Digital share (non-cash) by count and by value, with growth. Units: rupees (after unit fix).
DROP VIEW IF EXISTS kpi_digital_month;
CREATE VIEW kpi_digital_month AS
WITH m AS (
  SELECT d.year_month, COUNT(*) AS pay_cnt, SUM(f.amount_inr) AS pay_val,
         SUM(f.is_digital) AS dig_cnt, SUM(CASE WHEN f.is_digital=1 THEN f.amount_inr ELSE 0 END) AS dig_val
  FROM fact_payment f JOIN dim_date d ON d.date_key = f.date_key GROUP BY d.year_month),
s AS (SELECT *, dig_cnt*1.0/pay_cnt AS share_count, dig_val/pay_val AS share_value FROM m)
SELECT *,
  share_value - LAG(share_value,1)  OVER (ORDER BY year_month)                       AS share_value_mom_pp,
  share_value/LAG(share_value,1)  OVER (ORDER BY year_month) - 1                     AS share_value_mom_rel,
  share_value - LAG(share_value,12) OVER (ORDER BY year_month)                       AS share_value_yoy_pp,
  share_value/LAG(share_value,12) OVER (ORDER BY year_month) - 1                     AS share_value_yoy_rel,
  share_count - LAG(share_count,1)  OVER (ORDER BY year_month)                       AS share_count_mom_pp,
  share_count/LAG(share_count,1)  OVER (ORDER BY year_month) - 1                     AS share_count_mom_rel,
  share_count - LAG(share_count,12) OVER (ORDER BY year_month)                       AS share_count_yoy_pp,
  share_count/LAG(share_count,12) OVER (ORDER BY year_month) - 1                     AS share_count_yoy_rel
FROM s;

-- Average ticket by channel and month (rupees per payment)
DROP VIEW IF EXISTS kpi_ticket_channel_month;
CREATE VIEW kpi_ticket_channel_month AS
SELECT d.year_month, c.channel, COUNT(*) AS payments, SUM(f.amount_inr) AS value_inr, AVG(f.amount_inr) AS avg_ticket_inr
FROM fact_payment f JOIN dim_date d ON d.date_key = f.date_key JOIN dim_channel c ON c.channel_key = f.channel_key
GROUP BY d.year_month, c.channel;
