-- Tables only. Secondary indexes and the materialized view are in 02_tuning.sql,
-- so that the query plans can be captured before and after. Statements end with "/".
CREATE TABLE dim_station (
  station_code  VARCHAR2(8 CHAR) CONSTRAINT pk_dim_station PRIMARY KEY,
  station_name  VARCHAR2(80 CHAR),
  zone_code     VARCHAR2(8 CHAR),
  lat           NUMBER(10,7),
  lon           NUMBER(10,7),
  coord_source  VARCHAR2(4 CHAR) NOT NULL CHECK (coord_source IN ('code','name','none'))
)
/
CREATE TABLE dim_train (
  train_no    VARCHAR2(5 CHAR) CONSTRAINT pk_dim_train PRIMARY KEY,
  train_name  VARCHAR2(80 CHAR),
  type_code   VARCHAR2(20 CHAR),
  n_stops     NUMBER(3) NOT NULL
)
/
CREATE TABLE dim_train_stop (
  train_no      VARCHAR2(5 CHAR) NOT NULL REFERENCES dim_train,
  station_no    NUMBER(3) NOT NULL,
  station_code  VARCHAR2(8 CHAR) NOT NULL,
  median_delay  NUMBER(6),
  p90_delay     NUMBER(6),
  history_runs  NUMBER(6),
  CONSTRAINT pk_dim_train_stop PRIMARY KEY (train_no, station_no)
)
/
CREATE TABLE dim_section (
  section_id     NUMBER(9) CONSTRAINT pk_dim_section PRIMARY KEY,
  from_code      VARCHAR2(8 CHAR) NOT NULL,
  to_code        VARCHAR2(8 CHAR) NOT NULL,
  cluster_label  NUMBER(2),
  artefact       VARCHAR2(20 CHAR),  -- why it is probably not a real loss (ml/artefacts.py), else null
  CONSTRAINT uq_dim_section UNIQUE (from_code, to_code)
)
/
-- one row per section per run start date; monthly range partitions created on demand
CREATE TABLE fact_section_day (
  section_id            NUMBER(9) NOT NULL,
  run_date              DATE NOT NULL,
  n_obs                 NUMBER(6) NOT NULL,
  n_added               NUMBER(6) NOT NULL,
  sum_delay_added       NUMBER(9) NOT NULL,
  median_delay_added    NUMBER(6) NOT NULL,
  n_into_last_stop      NUMBER(6) NOT NULL,
  sum_added_last_stop   NUMBER(9) NOT NULL
)
PARTITION BY RANGE (run_date) INTERVAL (NUMTOYMINTERVAL(1, 'MONTH'))
(PARTITION p_first VALUES LESS THAN (DATE '2025-03-01'))
/
CREATE TABLE app_user (
  user_id        NUMBER GENERATED ALWAYS AS IDENTITY CONSTRAINT pk_app_user PRIMARY KEY,
  username       VARCHAR2(50 CHAR) NOT NULL CONSTRAINT uq_app_user UNIQUE,
  password_hash  VARCHAR2(100 CHAR) NOT NULL,
  user_role      VARCHAR2(20 CHAR) NOT NULL CHECK (user_role IN ('VIEWER','CONTROLLER'))
)
/
CREATE TABLE refresh_log (
  refreshed_at  TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
  mv_rows       NUMBER NOT NULL
)
/
