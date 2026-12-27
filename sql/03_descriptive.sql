-- 03. Descriptive tables.

-- (a) Did the policy actually change the roads? Speed-limit mix of collisions on built-up roads, by quarter.
CREATE OR REPLACE TABLE speed_mix AS
SELECT
    nation,
    date_trunc('quarter', d)::DATE                  AS quarter,
    avg((speed_limit = 20)::INT)                    AS share_20,
    count(*)                                        AS n
FROM collisions
WHERE nation IN ('E', 'W') AND speed_limit IN (20, 30)
  AND d BETWEEN DATE '2021-04-01' AND DATE '2026-06-30'
GROUP BY ALL
ORDER BY nation, quarter;

-- (b) Monthly built-up-road casualties by nation (for the indexed trend chart)
CREATE OR REPLACE TABLE nation_monthly AS
SELECT
    nation,
    month,
    sum(cas_built)   AS cas_built,
    sum(ksi_built)   AS ksi_built,
    sum(cas_fast)    AS cas_fast
FROM panel
GROUP BY ALL
ORDER BY nation, month;

-- (c) Before / after totals for Wales and England, per 12 months
CREATE OR REPLACE TABLE before_after AS
SELECT
    nation,
    CASE WHEN post = 1 THEN 'after' ELSE 'before' END AS period,
    count(DISTINCT month)                              AS months,
    sum(coll_built) * 12.0 / count(DISTINCT month)     AS coll_built_per_year,
    sum(cas_built)  * 12.0 / count(DISTINCT month)     AS cas_built_per_year,
    sum(ksi_built)  * 12.0 / count(DISTINCT month)     AS ksi_built_per_year,
    sum(cas_fast)   * 12.0 / count(DISTINCT month)     AS cas_fast_per_year
FROM panel
GROUP BY ALL
ORDER BY nation, period DESC;

-- (d) When collisions happen: day of week x hour (Great Britain, 2025)
CREATE OR REPLACE TABLE dow_hour AS
SELECT dow, hour, count(*) AS n
FROM collisions
WHERE year(d) = 2025 AND hour BETWEEN 0 AND 23
GROUP BY ALL;

-- (e) Who gets hurt: casualties by deprivation decile of their home area.
-- Each decile holds roughly a tenth of the population, so shares compare like rates.
CREATE OR REPLACE TABLE deprivation AS
SELECT
    imd_decile,
    count(*)                                              AS casualties,
    sum((casualty_type = 0 AND age BETWEEN 0 AND 15)::INT) AS child_pedestrians,
    sum((casualty_type = 0)::INT)                          AS pedestrians,
    sum((casualty_type = 9)::INT)                          AS car_occupants
FROM casualties
WHERE imd_decile BETWEEN 1 AND 10
GROUP BY imd_decile
ORDER BY imd_decile;
