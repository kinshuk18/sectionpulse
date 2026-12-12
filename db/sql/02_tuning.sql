-- Applied after loading. Statements end with "/".
CREATE UNIQUE INDEX ix_fact_section_date ON fact_section_day (section_id, run_date) LOCAL
/
-- Monthly roll-up used for ranking. Observations into a run's last stop are excluded,
-- the same definition as ml/bottlenecks.py.
CREATE MATERIALIZED VIEW mv_section_month
BUILD IMMEDIATE
REFRESH COMPLETE ON DEMAND
AS
SELECT section_id,
       TRUNC(run_date, 'MM') AS month_start,
       COUNT(*) AS n_days,
       SUM(CASE WHEN sum_delay_added - sum_added_last_stop > 0 THEN 1 ELSE 0 END) AS adding_days,
       SUM(n_obs - n_into_last_stop) AS n_obs,
       SUM(sum_delay_added - sum_added_last_stop) AS sum_added
FROM fact_section_day
WHERE n_obs > n_into_last_stop
GROUP BY section_id, TRUNC(run_date, 'MM')
/
CREATE INDEX ix_mv_section_month ON mv_section_month (month_start, section_id)
/
BEGIN
  DBMS_STATS.GATHER_SCHEMA_STATS(USER);
END;
/
