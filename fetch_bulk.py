
import pandas as pd
from pathlib import Path

from fetch_data import get_api_data, BASE_URL


# --------------------------------------------------
# 1. CONFIGURATION
# --------------------------------------------------

DATE_FROM = "2026-10-01T00:00:00+05:30"
DATE_TO = "2026-12-06T00:00:00+05:30"

# Test only these two stations first
TEST_STATION_IDS = None

# Parameters we want
TARGET_PARAMETERS = {"pm25", "pm10"}

# Output directory
OUTPUT_DIR = Path("data/raw")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. LOAD SELECTED STATIONS
# --------------------------------------------------

stations = pd.read_csv("data/stations_coverage.csv")

# Keep only stations marked as Yes
stations = stations[
    stations["selected"].str.strip().str.lower() == "yes"
]

print("Total selected stations:", len(stations))


# --------------------------------------------------
# 3. PROCESS EACH TEST STATION
# --------------------------------------------------

# If TEST_STATION_IDS is None, process all 9 selected stations.
# Otherwise, process only the specified test stations.

if TEST_STATION_IDS is None:
    test_stations = stations.copy()
else:
    test_stations = stations[
        stations["id"].isin(TEST_STATION_IDS)
    ]

print("\nStations being processed:")
print(test_stations[["city", "id", "name"]])

for _, station in test_stations.iterrows():

    station_id = int(station["id"])
    station_name = station["name"]
    city = station["city"]

    print("\n" + "=" * 60)
    print(f"Processing station: {station_name}")
    print(f"Station ID: {station_id}")
    print(f"City: {city}")
    print("=" * 60)


    # --------------------------------------------------
    # 3A. FETCH STATION SENSORS
    # --------------------------------------------------

    sensors_url = f"{BASE_URL}/locations/{station_id}/sensors"

    sensor_params = {
        "limit": 1000,
        "page": 1
    }

    sensor_data = get_api_data(
        sensors_url,
        params=sensor_params
    )

    sensors = sensor_data.get("results", [])

    print(f"\nTotal sensors found: {len(sensors)}")


    # --------------------------------------------------
    # 3B. FILTER PM2.5 AND PM10 SENSORS
    # --------------------------------------------------

    target_sensors = []

    print("\nPM2.5 and PM10 sensors:")

    for sensor in sensors:

        parameter_info = sensor.get("parameter") or {}

        parameter = parameter_info.get("name")
        unit = parameter_info.get("units")
        sensor_id = sensor.get("id")

        if parameter in TARGET_PARAMETERS:

            target_sensors.append({
                "sensor_id": sensor_id,
                "parameter": parameter,
                "unit": unit
            })

            print(
                f"Sensor ID: {sensor_id} | "
                f"Parameter: {parameter} | "
                f"Unit: {unit}"
            )


    # --------------------------------------------------
    # 3C. FETCH HOURLY DATA FOR EACH SENSOR
    # --------------------------------------------------

    station_records = []

    for sensor in target_sensors:

        sensor_id = sensor["sensor_id"]
        parameter = sensor["parameter"]
        unit = sensor["unit"]

        print(
            f"\nFetching hourly data for "
            f"{parameter} | Sensor ID: {sensor_id}"
        )

        hours_url = f"{BASE_URL}/sensors/{sensor_id}/hours"

        params = {
            "datetime_from": DATE_FROM,
            "datetime_to": DATE_TO,
            "limit": 1000,
            "page": 1
        }

        sensor_record_count = 0

        # Pagination
        while True:

            hourly_data = get_api_data(
                hours_url,
                params=params
            )

            results = hourly_data.get("results", [])

            if not results:
                break

            for item in results:

                period = item.get("period") or {}
                datetime_from = period.get("datetimeFrom") or {}

                station_records.append({

                    "station_id": station_id,
                    "station_name": station_name,
                    "city": city,
                    "parameter": parameter,
                    "value": item.get("value"),
                    "unit": unit,
                    "sensor_id": sensor_id,
                    "timestamp": datetime_from.get("local")

                })

            sensor_record_count += len(results)

            print(
                f"Page {params['page']}: "
                f"{len(results)} records fetched"
            )

            # Stop if fewer than 1000 records are returned
            if len(results) < 1000:
                break

            params["page"] += 1

        print(
            f"Total records for sensor {sensor_id}: "
            f"{sensor_record_count}"
        )


    # --------------------------------------------------
    # 3D. SAVE STATION DATA TO CSV
    # --------------------------------------------------

    station_df = pd.DataFrame(station_records)

    output_file = OUTPUT_DIR / f"station_{station_id}.csv"

    station_df.to_csv(
        output_file,
        index=False
    )

    print("\nStation processing completed.")
    print(f"Total records saved: {len(station_df)}")
    print(f"File saved at: {output_file}")

    if not station_df.empty:

        print("\nFirst 5 rows:")
        print(station_df.head())


print("\n" + "=" * 60)
print("TEST FETCHING COMPLETED")
print("=" * 60)
