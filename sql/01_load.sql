-- 01. Load DfT STATS19 collisions and casualties (2021-2025 published + 2026 provisional).
-- {collision_files} and {casualty_files} are filled in by run.py.

CREATE OR REPLACE TABLE collisions AS
SELECT
    collision_index,
    strptime(date, '%d/%m/%Y')::DATE                       AS d,
    date_trunc('month', strptime(date, '%d/%m/%Y'))::DATE  AS month,
    CAST(day_of_week AS INTEGER)                           AS dow,       -- 1 = Sunday
    TRY_CAST(left(time, 2) AS INTEGER)                     AS hour,
    local_authority_ons_district                           AS la,
    left(local_authority_ons_district, 1)                  AS nation,    -- E / W / S
    TRY_CAST(speed_limit AS INTEGER)                       AS speed_limit,
    CAST(collision_severity AS INTEGER)                    AS severity,  -- 1 fatal, 2 serious, 3 slight
    CAST(number_of_casualties AS INTEGER)                  AS n_casualties,
    CAST(urban_or_rural_area AS INTEGER)                   AS urban_rural
FROM read_csv({collision_files}, union_by_name = true, all_varchar = true)
QUALIFY row_number() OVER (PARTITION BY collision_index ORDER BY collision_year DESC) = 1;

CREATE OR REPLACE TABLE casualties AS
SELECT
    k.collision_index,
    CAST(k.casualty_class AS INTEGER)       AS casualty_class,     -- 1 driver/rider, 2 passenger, 3 pedestrian
    CAST(k.casualty_type AS INTEGER)        AS casualty_type,      -- 0 pedestrian, 1 cyclist, ...
    TRY_CAST(k.age_of_casualty AS INTEGER)  AS age,
    CAST(k.casualty_severity AS INTEGER)    AS severity,
    TRY_CAST(k.casualty_imd_decile AS INTEGER) AS imd_decile,      -- 1 = most deprived home area
    k.escooter_flag = '1'                   AS escooter,
    -- severity-adjusted "killed or seriously injured": fatal counts 1, otherwise DfT's probability of serious
    CASE WHEN k.casualty_severity = '1' THEN 1.0
         ELSE coalesce(TRY_CAST(k.casualty_adjusted_severity_serious AS DOUBLE),
                       CASE WHEN k.casualty_severity = '2' THEN 1.0 ELSE 0.0 END) END AS ksi_adj
FROM read_csv({casualty_files}, union_by_name = true, all_varchar = true) k
QUALIFY row_number() OVER (PARTITION BY k.collision_index, k.vehicle_reference, k.casualty_reference
                           ORDER BY k.collision_year DESC) = 1;
