
import pandas as pd

# Load station 301 cleaned hourly data
df = pd.read_csv("data/clean/station_301_hourly.csv")

df["timestamp"] = pd.to_datetime(df["timestamp"])

df = df.sort_values("timestamp").set_index("timestamp")

# Create a complete hourly timeline.
# Missing hours will become NaN.
full = pd.date_range(
    start=df.index.min(),
    end=df.index.max(),
    freq="h"
)

print("Original hourly rows:", len(df))
print("Complete hourly timeline:", len(full))
print("Missing hours:", len(full) - len(df))


# Check PM2.5 and PM10 separately
for parameter in ["pm25", "pm10"]:

    print("\n" + "=" * 60)
    print("PARAMETER:", parameter)
    print("=" * 60)

    # Reindex to ensure gaps break consecutive runs
    s = df[parameter].reindex(full)

    # A new run starts whenever the value changes.
    # Missing hours also break a run.
    run_id = s.ne(s.shift()).cumsum()

    run_len = s.groupby(run_id).transform("size")

    # Keep runs with at least 3 identical hourly readings
    # and values >= 50.
    qualifying = (
        (run_len >= 3)
        & (s >= 50)
        & s.notna()
    )

    print(
        "Hours in runs >= 3 and value >= 50:",
        int(qualifying.sum())
    )

    print("\nRun length distribution:")

    qualifying_runs = (
        pd.DataFrame({
            "value": s[qualifying],
            "run_id": run_id[qualifying],
            "run_length": run_len[qualifying]
        })
        .drop_duplicates("run_id")
    )

    if qualifying_runs.empty:
        print("No qualifying runs found.")
    else:
        print(
            qualifying_runs["run_length"]
            .value_counts()
            .sort_index()
        )

        print("\nLongest repeated runs:")

        run_details = []

        for rid, group in pd.DataFrame({
            "value": s,
            "run_id": run_id
        }).groupby("run_id"):

            if group["value"].isna().any():
                continue

            value = group["value"].iloc[0]
            length = len(group)

            if length >= 3 and value >= 50:
                run_details.append({
                    "value": value,
                    "hours": length,
                    "start": group.index.min(),
                    "end": group.index.max()
                })

        details = pd.DataFrame(run_details)

        print(
            details.sort_values(
                "hours",
                ascending=False
            ).head(10).to_string(index=False)
        )
