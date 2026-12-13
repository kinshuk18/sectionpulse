CREATE OR REPLACE PACKAGE pkg_bottleneck AS
  c_max_limit CONSTANT PLS_INTEGER := 500;

  -- Sections ranked by persistence (share of days that add delay), then mean added minutes,
  -- over whole months from p_from to p_to inclusive. p_zone filters on the starting station.
  -- p_flagged = 0 leaves out likely artefacts; 1 lists only those.
  -- p_order: 'share' (share of days, the default), 'total' (minutes added over the period) or
  -- 'perTrain' (minutes added per train run). Ties fall back to share, then minutes per train.
  PROCEDURE rank_sections(
    p_from      IN  DATE,
    p_to        IN  DATE,
    p_min_days  IN  PLS_INTEGER,
    p_zone      IN  VARCHAR2,
    p_limit     IN  PLS_INTEGER,
    p_flagged   IN  PLS_INTEGER,
    p_result    OUT SYS_REFCURSOR,
    p_order     IN  VARCHAR2 DEFAULT 'share');

  PROCEDURE refresh_all;
END pkg_bottleneck;
/
CREATE OR REPLACE PACKAGE BODY pkg_bottleneck AS

  PROCEDURE rank_sections(
    p_from      IN  DATE,
    p_to        IN  DATE,
    p_min_days  IN  PLS_INTEGER,
    p_zone      IN  VARCHAR2,
    p_limit     IN  PLS_INTEGER,
    p_flagged   IN  PLS_INTEGER,
    p_result    OUT SYS_REFCURSOR,
    p_order     IN  VARCHAR2 DEFAULT 'share') IS
  BEGIN
    IF p_from IS NULL OR p_to IS NULL OR p_from > p_to THEN
      RAISE_APPLICATION_ERROR(-20001, 'p_from must be on or before p_to');
    END IF;
    IF p_min_days IS NULL OR p_min_days < 1 THEN
      RAISE_APPLICATION_ERROR(-20002, 'p_min_days must be at least 1');
    END IF;
    IF p_limit IS NULL OR p_limit < 1 OR p_limit > c_max_limit THEN
      RAISE_APPLICATION_ERROR(-20003, 'p_limit must be between 1 and ' || c_max_limit);
    END IF;
    IF p_flagged IS NULL OR p_flagged NOT IN (0, 1) THEN
      RAISE_APPLICATION_ERROR(-20004, 'p_flagged must be 0 or 1');
    END IF;
    IF p_order IS NULL OR p_order NOT IN ('share', 'total', 'perTrain') THEN
      RAISE_APPLICATION_ERROR(-20005, 'p_order must be share, total or perTrain');
    END IF;

    OPEN p_result FOR
      WITH agg AS (
        SELECT section_id,
               SUM(n_days) AS n_days,
               SUM(n_obs) AS n_obs,
               SUM(adding_days) / SUM(n_days) AS persistence,
               SUM(sum_added) / SUM(n_obs) AS mean_added,
               SUM(sum_added) AS total_added
        FROM mv_section_month
        WHERE month_start BETWEEN TRUNC(p_from, 'MM') AND TRUNC(p_to, 'MM')
        GROUP BY section_id
        HAVING SUM(n_days) >= p_min_days
      )
      SELECT s.section_id, s.from_code, s.to_code,
             f.station_name AS from_name, t.station_name AS to_name, f.zone_code,
             f.lat AS from_lat, f.lon AS from_lon, t.lat AS to_lat, t.lon AS to_lon,
             a.n_days, a.n_obs, a.persistence, a.mean_added, s.cluster_label, s.artefact
      FROM agg a
      JOIN dim_section s ON s.section_id = a.section_id
      LEFT JOIN dim_station f ON f.station_code = s.from_code
      LEFT JOIN dim_station t ON t.station_code = s.to_code
      WHERE (p_zone IS NULL OR f.zone_code = p_zone)
        AND CASE WHEN s.artefact IS NULL THEN 0 ELSE 1 END = p_flagged
      ORDER BY CASE p_order WHEN 'total' THEN a.total_added
                            WHEN 'perTrain' THEN a.mean_added
                            ELSE a.persistence END DESC,
               a.persistence DESC, a.mean_added DESC, s.from_code, s.to_code
      FETCH FIRST p_limit ROWS ONLY;
  END rank_sections;

  PROCEDURE refresh_all IS
    v_rows NUMBER;
  BEGIN
    DBMS_MVIEW.REFRESH('MV_SECTION_MONTH', method => 'C');
    DBMS_STATS.GATHER_TABLE_STATS(USER, 'MV_SECTION_MONTH');
    SELECT COUNT(*) INTO v_rows FROM mv_section_month;
    INSERT INTO refresh_log (mv_rows) VALUES (v_rows);
    COMMIT;
  END refresh_all;

END pkg_bottleneck;
/
