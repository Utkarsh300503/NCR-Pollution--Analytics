CREATE DATABASE IF NOT EXISTS ncr_air;
USE ncr_air;

CREATE TABLE stations (
    station_id   INT PRIMARY KEY,
    station_name VARCHAR(100) NOT NULL,
    city         VARCHAR(30)  NOT NULL,
    in_analysis  TINYINT(1)   NOT NULL DEFAULT 1
);

CREATE TABLE readings_hourly (
    station_id        INT NOT NULL,
    ts                DATETIME NOT NULL,
    pm25              DECIMAL(6,1),
    pm10              DECIMAL(6,1),
    flag_inconsistent TINYINT(1) NOT NULL,
    flag_unverified   TINYINT(1) NOT NULL,
    flag_spike        TINYINT(1) NOT NULL,
    flag_stuck        TINYINT(1) NOT NULL,
    flag_flat TINYINT(1) NOT NULL,
    exclude_from_mean TINYINT(1) NOT NULL,
    PRIMARY KEY (station_id, ts),
    FOREIGN KEY (station_id) REFERENCES stations(station_id)
);