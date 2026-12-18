-- Dimensions (surrogate integer keys, except date_key = YYYYMMDD and loan_id which is a natural key).
DROP TABLE IF EXISTS dim_date;
CREATE TABLE dim_date AS
WITH RECURSIVE d(dt) AS (SELECT '{{FIRST_DATE}}' UNION ALL SELECT date(dt,'+1 day') FROM d WHERE dt < '{{AS_OF}}')
SELECT CAST(REPLACE(dt,'-','') AS INTEGER) AS date_key, dt AS date,
       CAST(strftime('%Y',dt) AS INTEGER) AS year, (CAST(strftime('%m',dt) AS INTEGER)+2)/3 AS quarter,
       CAST(strftime('%m',dt) AS INTEGER) AS month, strftime('%Y-%m',dt) AS year_month,
       CASE WHEN dt = date(dt,'start of month','+1 month','-1 day') THEN 1 ELSE 0 END AS is_month_end
FROM d;
CREATE UNIQUE INDEX ix_dd ON dim_date(date_key);

DROP TABLE IF EXISTS dim_branch;
CREATE TABLE dim_branch AS
SELECT ROW_NUMBER() OVER (ORDER BY state, branch_code) AS branch_key, branch_code, branch_name, state
FROM (SELECT DISTINCT state, branch_code, branch_name FROM stg_loans);
CREATE UNIQUE INDEX ix_db ON dim_branch(branch_key);

DROP TABLE IF EXISTS dim_product;
CREATE TABLE dim_product AS
SELECT ROW_NUMBER() OVER (ORDER BY product_code) AS product_key, product_code,
  CASE product_code WHEN 'JLG_GROUP' THEN 'Joint-liability group loan' WHEN 'MICRO_ENT' THEN 'Micro-enterprise loan'
                    WHEN 'AGRI_SEASN' THEN 'Agri / seasonal loan' WHEN 'CONSUMPTN' THEN 'Consumption loan' END AS product_name
FROM (SELECT DISTINCT product_code FROM stg_loans);
CREATE UNIQUE INDEX ix_dp ON dim_product(product_key);

DROP TABLE IF EXISTS dim_segment;
CREATE TABLE dim_segment AS
SELECT ROW_NUMBER() OVER (ORDER BY borrower_segment) AS segment_key, borrower_segment AS segment_name
FROM (SELECT DISTINCT borrower_segment FROM stg_loans);
CREATE UNIQUE INDEX ix_dsg ON dim_segment(segment_key);

DROP TABLE IF EXISTS dim_channel;
CREATE TABLE dim_channel(channel_key INTEGER, channel TEXT, is_digital INTEGER);
INSERT INTO dim_channel VALUES (1,'CASH',0),(2,'UPI',1),(3,'BANK_TRANSFER',1);

DROP TABLE IF EXISTS dim_loan;
CREATE TABLE dim_loan AS
SELECT loan_id, disbursement_date, cohort_month, loan_amount, tenure_months, emi_amount,
       emi_amount * tenure_months AS total_repayable
FROM stg_loans;
CREATE UNIQUE INDEX ix_dl ON dim_loan(loan_id);
