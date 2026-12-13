-- PL/SQL package tests. Run: .venv/bin/python -m db.run_tests
-- Each block raises on failure and prints PASS otherwise. Blocks end with "/".

-- ranking respects the limit, the minimum sample and the sort order
DECLARE
  cur SYS_REFCURSOR;
  v_id NUMBER; v_from VARCHAR2(8); v_to VARCHAR2(8); v_fn VARCHAR2(80); v_tn VARCHAR2(80); v_zone VARCHAR2(8);
  v_a NUMBER; v_b NUMBER; v_c NUMBER; v_d NUMBER;
  v_days NUMBER; v_obs NUMBER; v_p NUMBER; v_mean NUMBER; v_cluster NUMBER; v_art VARCHAR2(20);
  v_rows PLS_INTEGER := 0; v_prev NUMBER := 2;
BEGIN
  pkg_bottleneck.rank_sections(DATE '2025-02-01', DATE '2026-02-28', 30, NULL, 25, 0, cur);
  LOOP
    FETCH cur INTO v_id, v_from, v_to, v_fn, v_tn, v_zone, v_a, v_b, v_c, v_d, v_days, v_obs, v_p, v_mean, v_cluster, v_art;
    EXIT WHEN cur%NOTFOUND;
    v_rows := v_rows + 1;
    IF v_art IS NOT NULL THEN RAISE_APPLICATION_ERROR(-20104, 'flagged section in the main ranking'); END IF;
    IF v_days < 30 THEN RAISE_APPLICATION_ERROR(-20100, 'min days not applied'); END IF;
    IF v_p > v_prev THEN RAISE_APPLICATION_ERROR(-20101, 'not sorted by persistence'); END IF;
    IF v_p < 0 OR v_p > 1 THEN RAISE_APPLICATION_ERROR(-20102, 'persistence out of range'); END IF;
    v_prev := v_p;
  END LOOP;
  CLOSE cur;
  IF v_rows <> 25 THEN RAISE_APPLICATION_ERROR(-20103, 'expected 25 rows, got ' || v_rows); END IF;
  DBMS_OUTPUT.PUT_LINE('PASS ranking limit, sample floor and order');
END;
/
-- the top section's figures agree with a recomputation from the fact table
DECLARE
  cur SYS_REFCURSOR;
  v_id NUMBER; v_from VARCHAR2(8); v_to VARCHAR2(8); v_fn VARCHAR2(80); v_tn VARCHAR2(80); v_zone VARCHAR2(8);
  v_a NUMBER; v_b NUMBER; v_c NUMBER; v_d NUMBER;
  v_days NUMBER; v_obs NUMBER; v_p NUMBER; v_mean NUMBER; v_cluster NUMBER; v_art VARCHAR2(20);
  f_days NUMBER; f_p NUMBER; f_mean NUMBER;
BEGIN
  pkg_bottleneck.rank_sections(DATE '2025-06-01', DATE '2025-08-31', 30, NULL, 1, 0, cur);
  FETCH cur INTO v_id, v_from, v_to, v_fn, v_tn, v_zone, v_a, v_b, v_c, v_d, v_days, v_obs, v_p, v_mean, v_cluster, v_art;
  CLOSE cur;
  SELECT COUNT(*),
         AVG(CASE WHEN sum_delay_added - sum_added_last_stop > 0 THEN 1 ELSE 0 END),
         SUM(sum_delay_added - sum_added_last_stop) / SUM(n_obs - n_into_last_stop)
    INTO f_days, f_p, f_mean
    FROM fact_section_day
   WHERE section_id = v_id AND n_obs > n_into_last_stop
     AND run_date >= DATE '2025-06-01' AND run_date < DATE '2025-09-01';
  IF f_days <> v_days OR ABS(f_p - v_p) > 1e-9 OR ABS(f_mean - v_mean) > 1e-9 THEN
    RAISE_APPLICATION_ERROR(-20110, 'ranking disagrees with fact table');
  END IF;
  DBMS_OUTPUT.PUT_LINE('PASS ranking matches the fact table');
END;
/
-- zone filter
DECLARE
  cur SYS_REFCURSOR;
  v_id NUMBER; v_from VARCHAR2(8); v_to VARCHAR2(8); v_fn VARCHAR2(80); v_tn VARCHAR2(80); v_zone VARCHAR2(8);
  v_a NUMBER; v_b NUMBER; v_c NUMBER; v_d NUMBER;
  v_days NUMBER; v_obs NUMBER; v_p NUMBER; v_mean NUMBER; v_cluster NUMBER; v_art VARCHAR2(20);
  v_rows PLS_INTEGER := 0;
BEGIN
  pkg_bottleneck.rank_sections(DATE '2025-02-01', DATE '2026-02-28', 30, 'CR', 20, 0, cur);
  LOOP
    FETCH cur INTO v_id, v_from, v_to, v_fn, v_tn, v_zone, v_a, v_b, v_c, v_d, v_days, v_obs, v_p, v_mean, v_cluster, v_art;
    EXIT WHEN cur%NOTFOUND;
    v_rows := v_rows + 1;
    IF v_zone <> 'CR' THEN RAISE_APPLICATION_ERROR(-20120, 'zone filter not applied'); END IF;
  END LOOP;
  CLOSE cur;
  IF v_rows = 0 THEN RAISE_APPLICATION_ERROR(-20121, 'no rows for zone CR'); END IF;
  DBMS_OUTPUT.PUT_LINE('PASS zone filter');
END;
/
-- the flagged ranking holds only flagged sections
DECLARE
  cur SYS_REFCURSOR;
  v_id NUMBER; v_from VARCHAR2(8); v_to VARCHAR2(8); v_fn VARCHAR2(80); v_tn VARCHAR2(80); v_zone VARCHAR2(8);
  v_a NUMBER; v_b NUMBER; v_c NUMBER; v_d NUMBER;
  v_days NUMBER; v_obs NUMBER; v_p NUMBER; v_mean NUMBER; v_cluster NUMBER; v_art VARCHAR2(20);
  v_rows PLS_INTEGER := 0;
BEGIN
  pkg_bottleneck.rank_sections(DATE '2025-02-01', DATE '2026-02-28', 30, NULL, 20, 1, cur);
  LOOP
    FETCH cur INTO v_id, v_from, v_to, v_fn, v_tn, v_zone, v_a, v_b, v_c, v_d, v_days, v_obs, v_p, v_mean, v_cluster, v_art;
    EXIT WHEN cur%NOTFOUND;
    v_rows := v_rows + 1;
    IF v_art IS NULL THEN RAISE_APPLICATION_ERROR(-20150, 'unflagged section in the flagged ranking'); END IF;
  END LOOP;
  CLOSE cur;
  IF v_rows = 0 THEN RAISE_APPLICATION_ERROR(-20151, 'no flagged sections'); END IF;
  DBMS_OUTPUT.PUT_LINE('PASS flagged ranking');
END;
/
-- p_order: total minutes and minutes per train each sort the whole list in the package
DECLARE
  cur SYS_REFCURSOR;
  v_id NUMBER; v_from VARCHAR2(8); v_to VARCHAR2(8); v_fn VARCHAR2(80); v_tn VARCHAR2(80); v_zone VARCHAR2(8);
  v_a NUMBER; v_b NUMBER; v_c NUMBER; v_d NUMBER;
  v_days NUMBER; v_obs NUMBER; v_p NUMBER; v_mean NUMBER; v_cluster NUMBER; v_art VARCHAR2(20);
  v_rows PLS_INTEGER; v_prev NUMBER; v_key NUMBER; v_top VARCHAR2(20);
  TYPE t_orders IS TABLE OF VARCHAR2(10);
  v_orders t_orders := t_orders('total', 'perTrain');
BEGIN
  FOR i IN 1 .. v_orders.COUNT LOOP
    v_rows := 0; v_prev := NULL; v_top := NULL;
    pkg_bottleneck.rank_sections(DATE '2025-02-01', DATE '2026-02-28', 30, NULL, 50, 0, cur, v_orders(i));
    LOOP
      FETCH cur INTO v_id, v_from, v_to, v_fn, v_tn, v_zone, v_a, v_b, v_c, v_d, v_days, v_obs, v_p, v_mean, v_cluster, v_art;
      EXIT WHEN cur%NOTFOUND;
      v_rows := v_rows + 1;
      IF v_top IS NULL THEN v_top := v_from || '>' || v_to; END IF;
      v_key := CASE v_orders(i) WHEN 'total' THEN v_mean * v_obs ELSE v_mean END;
      IF v_prev IS NOT NULL AND v_key > v_prev + 1e-6 THEN
        RAISE_APPLICATION_ERROR(-20160, 'not sorted by ' || v_orders(i));
      END IF;
      v_prev := v_key;
    END LOOP;
    CLOSE cur;
    IF v_rows <> 50 THEN RAISE_APPLICATION_ERROR(-20161, 'expected 50 rows for ' || v_orders(i)); END IF;
    -- reports/officer_views.json: Kharagpur Jn to Santragachi Jn adds the most minutes
    IF v_orders(i) = 'total' AND v_top <> 'KGP>SRC' THEN
      RAISE_APPLICATION_ERROR(-20162, 'top by total is ' || v_top || ', expected KGP>SRC');
    END IF;
  END LOOP;
  BEGIN
    pkg_bottleneck.rank_sections(DATE '2025-02-01', DATE '2026-02-28', 30, NULL, 5, 0, cur, 'bogus');
    RAISE_APPLICATION_ERROR(-20163, 'no error for a bad p_order');
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE <> -20005 THEN RAISE; END IF;
  END;
  DBMS_OUTPUT.PUT_LINE('PASS sort order parameter (total, perTrain, validation)');
END;
/
-- invalid arguments raise the documented errors
DECLARE
  cur SYS_REFCURSOR;
  PROCEDURE expect(p_from DATE, p_to DATE, p_min PLS_INTEGER, p_limit PLS_INTEGER, p_code PLS_INTEGER) IS
  BEGIN
    pkg_bottleneck.rank_sections(p_from, p_to, p_min, NULL, p_limit, 0, cur);
    RAISE_APPLICATION_ERROR(-20130, 'no error for code ' || p_code);
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE <> p_code THEN RAISE; END IF;
  END;
BEGIN
  expect(DATE '2025-05-01', DATE '2025-04-01', 30, 10, -20001);
  expect(DATE '2025-04-01', DATE '2025-05-01', 0, 10, -20002);
  expect(DATE '2025-04-01', DATE '2025-05-01', 30, 100000, -20003);
  DBMS_OUTPUT.PUT_LINE('PASS argument validation');
END;
/
-- refresh rebuilds the view and logs it
DECLARE
  v_before NUMBER; v_after NUMBER; v_mv NUMBER; v_logged NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_before FROM refresh_log;
  pkg_bottleneck.refresh_all;
  SELECT COUNT(*) INTO v_after FROM refresh_log;
  SELECT COUNT(*) INTO v_mv FROM mv_section_month;
  SELECT MAX(mv_rows) KEEP (DENSE_RANK LAST ORDER BY refreshed_at) INTO v_logged FROM refresh_log;
  IF v_after <> v_before + 1 OR v_logged <> v_mv OR v_mv = 0 THEN
    RAISE_APPLICATION_ERROR(-20140, 'refresh not logged correctly');
  END IF;
  DBMS_OUTPUT.PUT_LINE('PASS refresh');
END;
/
