USE ncr_air;

-- Base daily view: a valid day has >= 16 usable PM2.5 hours after all cleaning flags.
-- NOTE: 04_station_decision.sql redefines this view to also exclude stations
-- with in_analysis = 0. Run 04 after this file.
CREATE OR REPLACE VIEW daily_pm25 AS
SELECT station_id,
       DATE(ts)            AS day,
       ROUND(AVG(pm25), 1) AS pm25_mean,
       COUNT(pm25)         AS valid_hours
FROM readings_hourly
WHERE exclude_from_mean = 0
GROUP BY station_id, DATE(ts)
HAVING COUNT(pm25) >= 16;