
import os
import time
import requests
import pandas as pd

from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone


# --------------------------------------------------
# 1. LOAD API KEY
# --------------------------------------------------

load_dotenv()

API_KEY = os.getenv("OPENAQ_API_KEY")

if not API_KEY:
    raise ValueError("OpenAQ API key not found. Check your .env file.")

BASE_URL = "https://api.openaq.org/v3"

HEADERS = {
    "X-API-Key": API_KEY
}


# --------------------------------------------------
# 2. DATE RANGE
# Fetch the last 7 days of measurements
# --------------------------------------------------

DATE_FROM = "2026-12-02T00:00:00+05:30"
DATE_TO = "2026-12-03T00:00:00+05:30"

# --------------------------------------------------
# 3. COMMON API REQUEST FUNCTION
# --------------------------------------------------

def get_api_data(url, params=None):

    response = requests.get(
        url,
        headers=HEADERS,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    time.sleep(0.2)

    return response.json()


# --------------------------------------------------
# 4. MAIN FUNCTION: FETCH ONE STATION
# --------------------------------------------------

def fetch_station(station_id):

    print(f"\nFetching station: {station_id}")

    # STEP A: Fetch station information

    url = f"{BASE_URL}/locations/{station_id}"

    data = get_api_data(url)

    if not data.get("results"):
        raise ValueError(f"Station {station_id} was not found.")

    location = data["results"][0]

    print("Station name:", location.get("name"))


    # STEP B: Fetch all sensors of this station

    sensor_url = f"{BASE_URL}/locations/{station_id}/sensors"

    sensors = []
    page = 1

    while True:

        params = {
            "limit": 1000,
            "page": page
        }

        data = get_api_data(sensor_url, params)

        results = data.get("results", [])

        sensors.extend(results)

        if len(results) < 1000:
            break

        page += 1

    print("Total sensors found:", len(sensors))


    # STEP C: Fetch measurements for each sensor

    records = []

    for sensor in sensors:

        sensor_id = sensor["id"]

        parameter = sensor.get("parameter") or {}

        parameter_name = parameter.get("name")
        parameter_unit = parameter.get("units")

        print(f"Fetching sensor {sensor_id}: {parameter_name}")

        measurement_url = (
            f"{BASE_URL}/sensors/{sensor_id}/measurements"
        )

        page = 1

        while True:

            params = {
                "datetime_from": DATE_FROM,
                "datetime_to": DATE_TO,
                "limit": 1000,
                "page": page
            }

            data = get_api_data(measurement_url, params)

            measurements = data.get("results", [])

            if not measurements:
                break

            for item in measurements:

                period = item.get("period") or {}
                datetime_info = period.get("datetimeFrom") or {}

                coordinates = (
                    item.get("coordinates")
                    or location.get("coordinates")
                    or {}
                )

                records.append({

                    "location_id": station_id,

                    "location_name": location.get("name"),

                    "parameter": parameter_name,

                    "value": item.get("value"),

                    "unit": parameter_unit,

                    "datetimeUtc": datetime_info.get("utc"),

                    "datetimeLocal": datetime_info.get("local"),

                    "timezone": location.get("timezone"),

                    "latitude": coordinates.get("latitude"),

                    "longitude": coordinates.get("longitude"),

                    "country_iso": (
                        location.get("country") or {}
                    ).get("code"),

                    "isMobile": location.get("isMobile"),

                    "isMonitor": location.get("isMonitor"),

                    "owner_name": (
                        location.get("owner") or {}
                    ).get("name"),

                    "provider": (
                        location.get("provider") or {}
                    ).get("name")
                })

            if len(measurements) < 1000:
                break

            page += 1

    # STEP D: Convert collected records into DataFrame

    columns = [
        "location_id",
        "location_name",
        "parameter",
        "value",
        "unit",
        "datetimeUtc",
        "datetimeLocal",
        "timezone",
        "latitude",
        "longitude",
        "country_iso",
        "isMobile",
        "isMonitor",
        "owner_name",
        "provider"
    ]

    df = pd.DataFrame(records, columns=columns)

    return df


# --------------------------------------------------
# 5. EXECUTE FUNCTION AND SAVE CSV
# --------------------------------------------------

if __name__ == "__main__":

    df = fetch_station(6980)

    # Create the output directory if it doesn't exist
    os.makedirs("data/raw", exist_ok=True)

    # Save CSV
    output_file = "data/raw/noida_sector1_sample.csv"

    df.to_csv(output_file, index=False)

    print("\nData collection completed!")
    print("Total records:", len(df))
    print("CSV saved at:", output_file)
    print("\n--------------------------------")
    print("DATA COLLECTION COMPLETED")
    print("--------------------------------")

    print("Total records:", len(df))

    print("Unique parameters:", df["parameter"].nunique())

    print("\nAvailable parameters:")
    print(df["parameter"].unique())

    print("\nFirst 5 records:")
    print(df.head())

    print("\nCSV saved successfully:", output_file)
