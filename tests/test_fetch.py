import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
from datetime import date
from fetch_data import fetch_station

def test_fetch_station_date_range():
    df = fetch_station(
        6980,
        "2026-12-01T00:00:00+05:30",
        "2026-12-02T00:00:00+05:30"
    )

    df["datetimeLocal"] = (
        pd.to_datetime(df["datetimeLocal"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
    )

    min_date = df["datetimeLocal"].min().date()
    max_date = df["datetimeLocal"].max().date()

    assert not df.empty, "No measurements returned!"
    assert min_date == date(2026, 12, 1), f"Wrong minimum date: {min_date}"
    assert max_date == date(2026, 12, 1), f"Wrong maximum date: {max_date}"