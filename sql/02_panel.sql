-- 02. Council-area x month panel for the difference-in-differences.
-- Wales made 20mph the default on most 30mph roads on 17 September 2023, so the speed limit recorded on a
-- road changes with the policy. Outcomes are therefore defined on "built-up roads" = 20 OR 30mph,
-- which covers the same roads before and after. Roads of 40mph+ were not changed and act as a placebo.
-- Window: Apr 2021 (after lockdowns) to Jun 2026 (last complete provisional month). Sept 2023 is dropped.

-- Keep council areas recorded in every year 2021-2026, so boundary or code changes
-- don't create artificial zero months.
CREATE OR REPLACE TABLE la_list AS
SELECT la, any_value(nation) AS nation
FROM collisions
WHERE nation IN ('E', 'W') AND la IS NOT NULL AND length(la) = 9
GROUP BY la
HAVING count(DISTINCT year(d)) = 6;

CREATE OR REPLACE TABLE months AS
SELECT unnest(generate_series(DATE '2021-04-01', DATE '2026-06-01', INTERVAL 1 MONTH))::DATE AS month;

CREATE OR REPLACE TABLE cas_by_collision AS
SELECT
    collision_index,
    count(*)                                         AS casualties,
    sum(ksi_adj)                                     AS ksi_adj,
    sum((casualty_type IN (0, 1))::INT)              AS ped_cyc,
    sum((casualty_type = 0 AND age < 16)::INT)       AS child_ped
FROM casualties
GROUP BY collision_index;

CREATE OR REPLACE TABLE panel AS
WITH agg AS (
    SELECT
        c.la,
        c.month,
        sum((c.speed_limit IN (20, 30))::INT)                                AS coll_built,
        sum(CASE WHEN c.speed_limit IN (20, 30) THEN k.casualties END)       AS cas_built,
        sum(CASE WHEN c.speed_limit IN (20, 30) THEN k.ksi_adj END)          AS ksi_built,
        sum(CASE WHEN c.speed_limit IN (20, 30) THEN k.ped_cyc END)          AS pedcyc_built,
        sum((c.speed_limit >= 40)::INT)                                      AS coll_fast,
        sum(CASE WHEN c.speed_limit >= 40 THEN k.casualties END)             AS cas_fast
    FROM collisions c
    LEFT JOIN cas_by_collision k USING (collision_index)
    GROUP BY c.la, c.month
)
SELECT
    l.la,
    l.nation,
    m.month,
    (l.nation = 'W')::INT                               AS wales,
    (m.month >= DATE '2023-10-01')::INT                 AS post,
    coalesce(a.coll_built, 0)    AS coll_built,
    coalesce(a.cas_built, 0)     AS cas_built,
    coalesce(a.ksi_built, 0)     AS ksi_built,
    coalesce(a.pedcyc_built, 0)  AS pedcyc_built,
    coalesce(a.coll_fast, 0)     AS coll_fast,
    coalesce(a.cas_fast, 0)      AS cas_fast
FROM la_list l
CROSS JOIN months m
LEFT JOIN agg a ON a.la = l.la AND a.month = m.month
WHERE m.month <> DATE '2023-09-01';
