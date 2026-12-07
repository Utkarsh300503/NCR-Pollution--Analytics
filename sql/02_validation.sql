SELECT COUNT(*) FROM readings_hourly;   
SELECT SUM(exclude_from_mean) FROM readings_hourly;
SELECT station_id, COUNT(*), MIN(ts), MAX(ts) FROM readings_hourly GROUP BY station_id;