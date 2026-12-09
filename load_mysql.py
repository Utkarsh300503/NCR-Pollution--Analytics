import os
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv()

url = URL.create(
    "mysql+pymysql",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host="localhost",
    port=3306,
    database="ncr_air",
)
engine = create_engine(url)

# --- stations ---
stations = pd.read_csv("data/stations_coverage.csv")
stations = stations[stations["selected"].str.lower() == "yes"]
stations = stations.rename(columns={"id": "station_id", "name": "station_name"})
stations = stations[["station_id", "station_name", "city"]]

# --- hourly readings ---
h = pd.read_csv("data/clean/hourly.csv")
h["ts"] = (pd.to_datetime(h["ts"], utc=True)
             .dt.tz_convert("Asia/Kolkata")
             .dt.tz_localize(None))          # MySQL DATETIME stores no timezone
flags = ["flag_inconsistent", "flag_unverified", "flag_spike",
         "flag_stuck", "exclude_from_mean","flag_flat"]
h[flags] = h[flags].astype(int)

# One transaction: either everything loads or nothing does
with engine.begin() as conn:
    conn.execute(text("DELETE FROM readings_hourly"))   # child first (foreign key)
    conn.execute(text("DELETE FROM stations"))
    stations.to_sql("stations", conn, if_exists="append", index=False)
    h.to_sql("readings_hourly", conn, if_exists="append", index=False, chunksize=2000)

print(f"Loaded {len(stations)} stations and {len(h)} hourly rows")