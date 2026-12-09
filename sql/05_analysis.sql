-- =====================================================================
-- 05_analysis.sql  |  NCR Air Quality Analytics
-- Prerequisites: 01_schema, load_mysql.py, 03_views, 04_station_decision
-- Notes:
--   * daily_pm25 already applies: exclude_from_mean = 0, in_analysis = 1,
--     and the 16-valid-hours rule per day.
--   * Window is 1 Oct - 5 Dec 2026 (December has only 5 days: read it with care).
-- =====================================================================
USE ncr_air;


-- ---------------------------------------------------------------------
-- Q1. Average PM2.5 per city per month
-- Question: which city is worst, and how does it change month to month?
-- Method: average of daily means, so every valid day has equal weight.
-- ---------------------------------------------------------------------
SELECT s.city,
       DATE_FORMAT(d.day, '%Y-%m')  AS month,
       ROUND(AVG(d.pm25_mean), 1)   AS avg_pm25,
       COUNT(*)                     AS station_days
FROM daily_pm25 d
JOIN stations s USING (station_id)
GROUP BY s.city, DATE_FORMAT(d.day, '%Y-%m')
ORDER BY month, avg_pm25 DESC;


-- ---------------------------------------------------------------------
-- Q2. Station ranking: share of valid days above 60 ug/m3
-- Question: which stations spend the most days above the 24-hour standard?
-- (60 ug/m3 is India's 24-hour PM2.5 standard; verify the figure.)
-- Technique: CTE + RANK() window function.
-- ---------------------------------------------------------------------
WITH stats AS (
    SELECT s.station_id,
           s.station_name,
           s.city,
           COUNT(*)                           AS valid_days,
           SUM(d.pm25_mean > 60)              AS days_above_60,
           ROUND(100 * AVG(d.pm25_mean > 60), 1) AS pct_days_above_60,
           ROUND(AVG(d.pm25_mean), 1)         AS avg_pm25
    FROM daily_pm25 d
    JOIN stations s USING (station_id)
    GROUP BY s.station_id, s.station_name, s.city
)
SELECT RANK() OVER (ORDER BY pct_days_above_60 DESC) AS rnk,
       station_name, city, valid_days, days_above_60, pct_days_above_60, avg_pm25
FROM stats
ORDER BY rnk;


-- ---------------------------------------------------------------------
-- Q3. Worst day per station
-- Question: when was each station's highest daily PM2.5?
-- Technique: ROW_NUMBER() with PARTITION BY.
-- ---------------------------------------------------------------------
WITH ranked AS (
    SELECT d.station_id,
           d.day,
           d.pm25_mean,
           ROW_NUMBER() OVER (PARTITION BY d.station_id
                              ORDER BY d.pm25_mean DESC) AS rn
    FROM daily_pm25 d
)
SELECT s.station_name, s.city, r.day AS worst_day, r.pm25_mean AS daily_pm25
FROM ranked r
JOIN stations s USING (station_id)
WHERE r.rn = 1
ORDER BY r.pm25_mean DESC;


-- ---------------------------------------------------------------------
-- Q4. 7-day rolling average of PM2.5 per station
-- Question: what is the smoothed trend, free of day-to-day noise?
-- The subquery averages the station's valid days in the last 7 CALENDAR
-- days (day - 6 .. day), so missing days are not silently skipped the way
-- a ROWS-based window would skip them.
-- ---------------------------------------------------------------------
SELECT s.station_name,
       d.day,
       d.pm25_mean,
       ROUND((SELECT AVG(d2.pm25_mean)
              FROM daily_pm25 d2
              WHERE d2.station_id = d.station_id
                AND d2.day BETWEEN d.day - INTERVAL 6 DAY AND d.day), 1) AS rolling_7d
FROM daily_pm25 d
JOIN stations s USING (station_id)
ORDER BY s.station_name, d.day;


-- ---------------------------------------------------------------------
-- Q5. Largest day-over-day jumps in PM2.5
-- Question: which stations saw the sharpest overnight deterioration?
-- LAG() compares with the previous valid day; the DATEDIFF filter keeps
-- only true consecutive calendar days.
-- ---------------------------------------------------------------------
WITH x AS (
    SELECT station_id, day, pm25_mean,
           LAG(day)       OVER w AS prev_day,
           LAG(pm25_mean) OVER w AS prev_mean
    FROM daily_pm25
    WINDOW w AS (PARTITION BY station_id ORDER BY day)
)
SELECT s.station_name,
       x.day,
       x.prev_mean,
       x.pm25_mean,
       ROUND(x.pm25_mean - x.prev_mean, 1) AS change_ug_m3
FROM x
JOIN stations s USING (station_id)
WHERE DATEDIFF(x.day, x.prev_day) = 1
ORDER BY change_ug_m3 DESC
LIMIT 10;


-- ---------------------------------------------------------------------
-- Q6. Weekday vs weekend, by city
-- Question: does PM2.5 differ on weekends?
-- DAYOFWEEK: 1 = Sunday, 7 = Saturday.
-- ---------------------------------------------------------------------
SELECT s.city,
       CASE WHEN DAYOFWEEK(d.day) IN (1, 7) THEN 'Weekend' ELSE 'Weekday' END AS day_type,
       ROUND(AVG(d.pm25_mean), 1) AS avg_pm25,
       COUNT(*)                   AS station_days
FROM daily_pm25 d
JOIN stations s USING (station_id)
GROUP BY s.city, day_type
ORDER BY s.city, day_type;


-- ---------------------------------------------------------------------
-- Q7. Hour-of-day profile (all analysed stations, clean hours only)
-- Question: at which time of day is the air worst?
-- Uses hourly rows directly, so the 16-hour daily rule does not apply.
-- ---------------------------------------------------------------------
SELECT HOUR(r.ts)                AS hour_of_day,
       ROUND(AVG(r.pm25), 1)     AS avg_pm25,
       COUNT(r.pm25)             AS readings
FROM readings_hourly r
JOIN stations s USING (station_id)
WHERE s.in_analysis = 1
  AND r.exclude_from_mean = 0
GROUP BY HOUR(r.ts)
ORDER BY hour_of_day;


-- ---------------------------------------------------------------------
-- Q8. SENSITIVITY CHECK: 8-9 Nov, with and without "unverified" hours
-- Question: does the peak finding depend on my flag_unverified rule?
-- Strict  = every cleaning flag applied (what the dashboard uses).
-- Lenient = keeps flag_unverified hours (PM2.5 > 300 with PM10 missing),
--           but still applies the inconsistent, spike, stuck and flat flags.
-- A large gap between the two means the finding is sensitive to that rule.
-- ---------------------------------------------------------------------
SELECT s.station_name,
       DATE(r.ts) AS day,
       ROUND(AVG(CASE WHEN r.exclude_from_mean = 0 THEN r.pm25 END), 1) AS mean_strict,
       COUNT(CASE WHEN r.exclude_from_mean = 0 THEN r.pm25 END)         AS hours_strict,
       ROUND(AVG(CASE WHEN r.flag_inconsistent = 0 AND r.flag_spike = 0
                       AND r.flag_stuck = 0 AND r.flag_flat = 0
                      THEN r.pm25 END), 1)                              AS mean_lenient,
       COUNT(CASE WHEN r.flag_inconsistent = 0 AND r.flag_spike = 0
                   AND r.flag_stuck = 0 AND r.flag_flat = 0
                  THEN r.pm25 END)                                      AS hours_lenient
FROM readings_hourly r
JOIN stations s USING (station_id)
WHERE s.in_analysis = 1
  AND DATE(r.ts) IN ('2026-11-08', '2026-11-09')
GROUP BY s.station_id, s.station_name, DATE(r.ts)
ORDER BY day, mean_strict DESC;

-- ---------------------------------------------------------------------
-- Q9. NCR-wide worst days
-- Question: which were the worst days across the region?
-- Only days where at least 5 stations have a valid daily mean, so one
-- station cannot define a "regional" day.
-- ---------------------------------------------------------------------
SELECT day,
       ROUND(AVG(pm25_mean), 1) AS ncr_avg_pm25,
       COUNT(*)                 AS stations_reporting
FROM daily_pm25
GROUP BY day
HAVING COUNT(*) >= 5
ORDER BY ncr_avg_pm25 DESC
LIMIT 10;