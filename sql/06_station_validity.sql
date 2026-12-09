USE ncr_air;

-- Valid days per station for ALL stations (ignores in_analysis, so excluded
-- stations still show their real coverage). A valid day has >= 16 usable
-- PM2.5 hours after all cleaning flags. Window: 66 days (1 Oct - 5 Dec).
WITH daily AS (
    SELECT station_id, DATE(ts) AS day
    FROM readings_hourly
    WHERE exclude_from_mean = 0
    GROUP BY station_id, DATE(ts)
    HAVING COUNT(pm25) >= 16
)
SELECT s.station_name,
       s.city,
       COUNT(d.day)                      AS valid_days,
       ROUND(COUNT(d.day) / 66 * 100, 1) AS pct_valid_days
FROM stations s
LEFT JOIN daily d USING (station_id)
GROUP BY s.station_id, s.station_name, s.city
ORDER BY valid_days;