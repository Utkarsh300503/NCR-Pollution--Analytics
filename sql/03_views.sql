USE ncr_air;

CREATE OR REPLACE VIEW daily_pm25 AS
SELECT station_id,
       DATE(ts)            AS day,
       ROUND(AVG(pm25), 1) AS pm25_mean,
       COUNT(pm25)         AS valid_hours
FROM readings_hourly
WHERE exclude_from_mean = 0
GROUP BY station_id, DATE(ts)
HAVING COUNT(pm25) >= 16;

SELECT s.station_name, s.city,
       COUNT(d.day)                      AS valid_days,
       ROUND(COUNT(d.day) / 66 * 100, 1) AS pct_valid_days
FROM stations s
LEFT JOIN daily_pm25 d USING (station_id)
GROUP BY s.station_id, s.station_name, s.city
ORDER BY valid_days;