import pandas as pd
from pathlib import Path

# --------------------------------------------------
# 1. CONFIGURATION
# --------------------------------------------------

RAW_DIR = Path("data/raw")
OUTPUT_DIR = Path("data/clean")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

STATION_IDS = [
    5613, 5634, 6358,       # Delhi
    5598, 6980,             # Noida
    301,                    # Gurugram
    10919,                  # Ghaziabad
    10820, 10908            # Faridabad
]

PARAMETERS = ["pm25", "pm10"]


# --------------------------------------------------
# 2. STUCK SENSOR DETECTION FUNCTION
# --------------------------------------------------

def stuck_flag(s, min_run=6, min_value=50):
    """
    Detect repeated values over consecutive hourly observations.

    Missing hours break a run because the series is reindexed
    to a complete hourly timeline before this function is called.

    Returns a boolean Series on the complete hourly index.
    """
    new_run = s.ne(s.shift()) | s.isna()
    run_id = new_run.cumsum()

    run_length = s.groupby(run_id).transform("size")

    flags = (
        (run_length >= min_run)
        & (s >= min_value)
        & s.notna()
    )

    return flags


# --------------------------------------------------
# 3. CLEAN ONE STATION
# --------------------------------------------------

def clean_station(station_id):

    print(f"\nProcessing station: {station_id}")

    input_file = RAW_DIR / f"station_{station_id}.csv"

    if not input_file.exists():
        raise FileNotFoundError(
            f"Missing station file: {input_file}"
        )

    # Load raw station data
    df = pd.read_csv(input_file)

    original_records = len(df)

    # Parse timestamps and convert to Asia/Kolkata
    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        utc=True
    ).dt.tz_convert("Asia/Kolkata")

    df["value"] = pd.to_numeric(
        df["value"],
        errors="coerce"
    )

    # Keep only required pollutants
    df = df[df["parameter"].isin(PARAMETERS)].copy()

    # --------------------------------------------------
    # 3A. REMOVE DUPLICATES
    # --------------------------------------------------

    before = len(df)

    df = df.drop_duplicates(
        subset=["sensor_id", "timestamp"]
    )

    duplicates_removed = before - len(df)

    # --------------------------------------------------
    # 3B. REMOVE NEGATIVE AND NULL VALUES
    # --------------------------------------------------

    before = len(df)

    df = df[
        df["value"].notna()
        & (df["value"] >= 0)
    ].copy()

    invalid_removed = before - len(df)

    # --------------------------------------------------
    # 3C. SELECT SENSOR WITH MOST READINGS
    # --------------------------------------------------

    selected_data = []
    selected_sensor_ids = {}

    for parameter in PARAMETERS:

        parameter_df = df[
            df["parameter"] == parameter
        ].copy()

        if parameter_df.empty:
            selected_sensor_ids[parameter] = None
            print(f"WARNING: No {parameter} readings")
            continue

        sensor_counts = (
            parameter_df.groupby("sensor_id")
            .size()
            .sort_values(ascending=False)
        )

        best_sensor_id = sensor_counts.index[0]

        selected_sensor_ids[parameter] = best_sensor_id

        best_sensor_data = parameter_df[
            parameter_df["sensor_id"] == best_sensor_id
        ].copy()

        selected_data.append(best_sensor_data)

        print(
            f"{parameter}: sensor {best_sensor_id}, "
            f"{len(best_sensor_data)} readings"
        )

    if not selected_data:
        raise ValueError(
            f"No PM2.5 or PM10 data for station {station_id}"
        )

    selected_df = pd.concat(
        selected_data,
        ignore_index=True
    )

    # --------------------------------------------------
    # 3D. PIVOT TO ONE ROW PER STATION-HOUR
    # --------------------------------------------------

    pivot = selected_df.pivot(
        index="timestamp",
        columns="parameter",
        values="value"
    )

    pivot.columns.name = None

    for parameter in PARAMETERS:
        if parameter not in pivot.columns:
            pivot[parameter] = float("nan")

    pivot = pivot[PARAMETERS].sort_index()

    # Complete hourly timeline for this station
    full_hours = pd.date_range(
        start=pivot.index.min(),
        end=pivot.index.max(),
        freq="h"
    )

    # Reindex each pollutant to the complete timeline
    full_data = pivot.reindex(full_hours)

    # --------------------------------------------------
    # 4. RULE 1: PM2.5 GREATER THAN 1.2 x PM10
    # --------------------------------------------------

    flag_inconsistent = (
        full_data["pm25"].notna()
        & full_data["pm10"].notna()
        & (full_data["pm25"] > 1.2 * full_data["pm10"])
    )

    # --------------------------------------------------
    # 5. RULE 2: UNVERIFIED HIGH PM2.5
    # --------------------------------------------------

    # Flag unusually high PM2.5 readings when PM10 is missing.
    flag_unverified = (
        (full_data["pm25"] > 300)
        & full_data["pm10"].isna()
    )

    # --------------------------------------------------
    # 6. RULE 3: PM2.5 SPIKE
    # --------------------------------------------------

    rolling_median = full_data["pm25"].rolling(
        window=7,
        center=True,
        min_periods=4
    ).median()

    flag_spike = (
        (full_data["pm25"] > 4 * rolling_median)
        & (full_data["pm25"] > 200)
    )

    # --------------------------------------------------
    # 7. RULE 4: STUCK VALUES
    # --------------------------------------------------

    stuck_3plus_pm25 = stuck_flag(
        full_data["pm25"],
        min_run=3,
        min_value=50
    )

    stuck_3plus_pm10 = stuck_flag(
        full_data["pm10"],
        min_run=3,
        min_value=50
    )

    stuck_6plus_pm25 = stuck_flag(
        full_data["pm25"],
        min_run=6,
        min_value=50
    )

    stuck_6plus_pm10 = stuck_flag(
        full_data["pm10"],
        min_run=6,
        min_value=50
    )

    # Counts are pollutant-hours, not unique station-hours
    stuck_3plus_count = (
        int(stuck_3plus_pm25.sum())
        + int(stuck_3plus_pm10.sum())
    )

    stuck_6plus_count = (
        int(stuck_6plus_pm25.sum())
        + int(stuck_6plus_pm10.sum())
    )

    # A station-hour is stuck if either pollutant is stuck
    flag_stuck = (
        stuck_6plus_pm25
        | stuck_6plus_pm10
    )

    # --------------------------------------------------
    # 8. BUILD FINAL HOURLY DATA
    # --------------------------------------------------

    # Save only hours where at least one pollutant has a reading.
    # Keep the complete timeline only for quality-flag calculations.
    observed_hours = full_data[
        full_data[PARAMETERS].notna().any(axis=1)
    ].copy()

    result = observed_hours.copy()

    result.insert(0, "station_id", station_id)

    # These Series align to the full hourly index. Pandas aligns
    # them by timestamp when assigning to observed_hours.
    result["flag_inconsistent"] = flag_inconsistent
    result["flag_unverified"] = flag_unverified
    result["flag_spike"] = flag_spike
    result["flag_stuck"] = flag_stuck

    result.index.name = "ts"
    result = result.reset_index()

    # Exclude flagged hours from future means.
    # Keep original pollutant values and all quality flags.
    result["exclude_from_mean"] = (
        result["flag_inconsistent"]
        | result["flag_unverified"]
        | result["flag_spike"]
        | result["flag_stuck"]
    )


    # Flat-sensor rule: a day with >= 16 usable PM2.5 hours and an intra-day
    # standard deviation below 2 ug/m3 means the sensor is flat-lined.
    usable = result[~result["exclude_from_mean"] & result["pm25"].notna()]
    day_stats = usable.groupby(usable["ts"].dt.date)["pm25"].agg(["count", "std"])
    flat_days = day_stats[(day_stats["count"] >= 16) & (day_stats["std"] < 2)].index
    flag_flat = result["ts"].dt.date.isin(flat_days)
    result["flag_flat"] = flag_flat
    result["exclude_from_mean"] = result["exclude_from_mean"] | flag_flat


    # --------------------------------------------------
    # 9. CLEANING LOG
    # --------------------------------------------------

    log = {
        "station_id": station_id,
        "original_records": original_records,
        "total_hours": len(result),
        "pm25_sensor_id": selected_sensor_ids["pm25"],
        "pm10_sensor_id": selected_sensor_ids["pm10"],
        "duplicates_removed": duplicates_removed,
        "invalid_removed": invalid_removed,
        "flag_inconsistent": int(flag_inconsistent.sum()),
        "flag_unverified": int(flag_unverified.sum()),
        "flag_spike": int(flag_spike.sum()),
        "stuck_3plus": stuck_3plus_count,
        "stuck_6plus": stuck_6plus_count,
        "flag_stuck_station_hours": int(flag_stuck.sum()),
        "flag_flat": int(flag_flat.sum()),
        # Count the union of flags, avoiding double-counting
        # station-hours that have more than one quality flag.
        "excluded_station_hours": int(
            result["exclude_from_mean"].sum()
        )
    }

    print(
        f"Station {station_id}: "
        f"{len(result)} hourly rows, "
        f"{log['flag_inconsistent']} inconsistent, "
        f"{log['flag_unverified']} unverified, "
        f"{log['flag_spike']} spikes, "
        f"{log['flag_stuck_station_hours']} stuck hours"
    )

    return result, log


# --------------------------------------------------
# 10. PROCESS ALL NINE STATIONS
# --------------------------------------------------

all_hourly_data = []
all_logs = []

for station_id in STATION_IDS:

    hourly_df, cleaning_log = clean_station(station_id)

    all_hourly_data.append(hourly_df)
    all_logs.append(cleaning_log)


# --------------------------------------------------
# 11. COMBINE AND SAVE
# --------------------------------------------------

final_hourly = pd.concat(
    all_hourly_data,
    ignore_index=True
)

final_log = pd.DataFrame(all_logs)

final_hourly = final_hourly.sort_values(
    ["station_id", "ts"]
).reset_index(drop=True)

final_log = final_log.sort_values(
    "station_id"
).reset_index(drop=True)

hourly_file = OUTPUT_DIR / "hourly.csv"
log_file = OUTPUT_DIR / "cleaning_log.csv"

final_hourly.to_csv(
    hourly_file,
    index=False
)

final_log.to_csv(
    log_file,
    index=False
)


# --------------------------------------------------
# 12. FINAL SUMMARY
# --------------------------------------------------

print("\n" + "=" * 65)
print("ALL STATIONS CLEANING COMPLETED")
print("=" * 65)

print("Stations processed:", final_hourly["station_id"].nunique())
print("Total hourly rows:", len(final_hourly))

print("\nCleaning log:")
print(final_log.to_string(index=False))

print("\nSaved files:")
print(hourly_file)
print(log_file)
