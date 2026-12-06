
import os
import time
import requests
import pandas as pd
from dotenv import load_dotenv

# Load API key
load_dotenv()

API_KEY = os.getenv("OPENAQ_API_KEY")

if not API_KEY:
    raise ValueError("OPENAQ_API_KEY not found in .env file")

BASE_URL = "https://api.openaq.org/v3"

HEADERS = {
    "X-API-Key": API_KEY
}

# Approximate city-centre coordinates
CITY_CENTERS = [
    {"city": "Delhi", "lat": 28.6139, "lon": 77.2090},
    {"city": "Noida", "lat": 28.589247, "lon": 77.321962},
    {"city": "Gurugram", "lat": 28.4595, "lon": 77.0266},
    {"city": "Ghaziabad", "lat": 28.6692, "lon": 77.4538},
    {"city": "Faridabad", "lat": 28.4089, "lon": 77.3178}
]

RADIUS_M = 5000


def find_stations(lat, lon, radius_m):

    url = f"{BASE_URL}/locations"

    params = {
        "coordinates": f"{lat},{lon}",
        "radius": radius_m,
        "iso": "IN",
        "limit": 1000
    }

    response = requests.get(
        url,
        headers=HEADERS,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    station_rows = []

    for loc in data.get("results", []):

        sensors = loc.get("sensors") or []

        row = {
            "id": loc["id"],
            "name": loc["name"],
            "parameters": [
                sensor["parameter"]["name"]
                for sensor in sensors
                if sensor.get("parameter")
                and sensor["parameter"].get("name")
            ],
            "first_date": (loc.get("datetimeFirst") or {}).get("local"),
            "last_date": (loc.get("datetimeLast") or {}).get("local")
        }

        station_rows.append(row)

    return station_rows


if __name__ == "__main__":

    all_stations = []

    # Search around all five cities
    for center in CITY_CENTERS:

        city = center["city"]

        print(f"\nSearching stations around {city}...")

        stations = find_stations(
            center["lat"],
            center["lon"],
            RADIUS_M
        )

        # Add city name to every station
        for station in stations:
            station["city"] = city

        all_stations.extend(stations)

        print(f"Stations found around {city}: {len(stations)}")

        # Short pause between API requests
        time.sleep(0.2)

    # Convert results into DataFrame
    df = pd.DataFrame(all_stations)

    # Remove duplicate station IDs
    df = df.drop_duplicates(subset="id", keep="first")

    # Put city column first
    df = df[
        ["city", "id", "name", "parameters", "first_date", "last_date"]
    ]

    # Save complete station coverage
    os.makedirs("data", exist_ok=True)

    output_file = "data/stations_coverage.csv"

    # Convert parameter lists into readable CSV values
    df["parameters"] = df["parameters"].apply(
        lambda values: ", ".join(values)
    )

    df.to_csv(output_file, index=False)

    print("\n========== STATION COVERAGE ==========")
    print(df.to_string(index=False))

    print("\nTotal unique stations:", len(df))
    print("Saved to:", output_file)

    # Apply the station selection criteria
    df["first_date_parsed"] = pd.to_datetime(
        df["first_date"], errors="coerce", utc=True
    )

    df["last_date_parsed"] = pd.to_datetime(
        df["last_date"], errors="coerce", utc=True
    )

    october_cutoff = pd.Timestamp("2026-10-01", tz="UTC")

    # Consider a station recent if it reported within the last 7 days
    recent_cutoff = (
        pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=7)
    )

    eligible = df[
        df["parameters"].str.contains(r"(^|, )pm25(,|$)", regex=True, na=False)
        & (df["last_date_parsed"] >= recent_cutoff)
        & (df["first_date_parsed"] <= october_cutoff)
    ].copy()

    print("\n========== ELIGIBLE STATIONS ==========")
    print(eligible[
        ["city", "id", "name", "first_date", "last_date"]
    ].to_string(index=False))

    print("\nEligible station count:", len(eligible))
