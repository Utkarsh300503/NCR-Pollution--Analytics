ALTER TABLE stations ADD COLUMN in_analysis TINYINT(1) NOT NULL DEFAULT 1;

-- Faridabad Sector 11: 53.0% valid days, below the 60% rule
UPDATE stations SET in_analysis = 0 WHERE station_id = 10908;

CREATE OR REPLACE VIEW daily_pm25 AS
SELECT r.station_id,
       DATE(r.ts)            AS day,
       ROUND(AVG(r.pm25), 1) AS pm25_mean,
       COUNT(r.pm25)         AS valid_hours
FROM readings_hourly r
JOIN stations s ON s.station_id = r.station_id
WHERE r.exclude_from_mean = 0
  AND s.in_analysis = 1
GROUP BY r.station_id, DATE(r.ts)
HAVING COUNT(r.pm25) >= 16;