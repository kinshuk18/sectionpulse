INSERT INTO dim_station VALUES ('AAA', 'ALPHA', 'NR', 28.0, 77.0, 'code')
/
INSERT INTO dim_station VALUES ('BBB', 'BETA', 'NR', 27.0, 78.0, 'code')
/
INSERT INTO dim_station VALUES ('CCC', 'GAMMA', 'CR', NULL, NULL, 'none')
/
INSERT INTO dim_train VALUES ('00961', 'TEST EXPRESS', 'EXP', 3)
/
INSERT INTO dim_train_stop VALUES ('00961', 1, 'AAA', 0, 5, 40)
/
INSERT INTO dim_train_stop VALUES ('00961', 2, 'BBB', 10, 30, 40)
/
INSERT INTO dim_train_stop VALUES ('00961', 3, 'CCC', 4, 25, 40)
/
INSERT INTO dim_section VALUES (1, 'AAA', 'BBB', 0, NULL)
/
INSERT INTO dim_section VALUES (2, 'BBB', 'CCC', NULL, NULL)
/
INSERT INTO dim_section VALUES (3, 'CCC', 'AAA', NULL, 'clock')
/
INSERT INTO fact_section_day
SELECT 3, DATE '2025-05-01' + LEVEL - 1, 1, 1, 60, 60, 0, 0 FROM dual CONNECT BY LEVEL <= 40
/
-- section 1 adds 5 minutes every day; section 2 adds on odd days only (20 of 40)
INSERT INTO fact_section_day
SELECT 1, DATE '2025-05-01' + LEVEL - 1, 2, 2, 10, 5, 0, 0 FROM dual CONNECT BY LEVEL <= 40
/
INSERT INTO fact_section_day
SELECT 2, DATE '2025-05-01' + LEVEL - 1, 1, MOD(LEVEL, 2), CASE MOD(LEVEL, 2) WHEN 1 THEN 4 ELSE -2 END,
       CASE MOD(LEVEL, 2) WHEN 1 THEN 4 ELSE -2 END, 0, 0
FROM dual CONNECT BY LEVEL <= 40
/
