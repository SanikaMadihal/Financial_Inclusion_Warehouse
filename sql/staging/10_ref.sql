-- Reference tables used by staging.
DROP TABLE IF EXISTS ref_month_end;
CREATE TABLE ref_month_end AS
WITH RECURSIVE m(d) AS (
  SELECT '2022-01-31'
  UNION ALL SELECT date(d,'start of month','+2 months','-1 day') FROM m WHERE d < '{{AS_OF}}')
SELECT d AS month_end, CAST(substr(d,1,4) AS INTEGER)*12 + CAST(substr(d,6,2) AS INTEGER) AS ym_idx FROM m;

-- Unit fixes found in profiling (see output/profiling_report.md): the UPI gateway started sending paise
-- on {{UPI_PAISE_FROM}}. Divisor is applied by source + effective date, so the rule is data, not buried in code.
DROP TABLE IF EXISTS cfg_unit_fix;
CREATE TABLE cfg_unit_fix(source_system TEXT, effective_from TEXT, divisor REAL, note TEXT);
INSERT INTO cfg_unit_fix VALUES ('UPI_GATEWAY','{{UPI_PAISE_FROM}}',100.0,'gateway switched from rupees to paise');
