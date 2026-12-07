# NCR Air Quality Analytics

An end-to-end analytics pipeline on real PM2.5 and PM10 data from eight analysed stations across Delhi NCR (Delhi, Noida, Gurugram, Ghaziabad, Faridabad), covering **1 Oct – 5 Dec 2026**.

**Business question:** Where and when is NCR air quality worst, and how much can we trust the sensor data behind that answer?

**Status:** Data collection and cleaning are complete. SQL analysis, dashboard and findings are in progress (see [Roadmap](#roadmap)).

**Pipeline:** OpenAQ API → Python (fetch, clean, flag) → MySQL → SQL analysis → dashboard

---

## 1. Data source

- **OpenAQ v3 API**, using the hourly aggregate endpoint (`/sensors/{id}/hours`).
- Pollutants: **PM2.5 and PM10** (µg/m³).
- Window: 1 Oct – 5 Dec 2026 (about 1,584 possible hours per pollutant per station).
- Raw pull: about 23,600 hourly records across 9 stations (not committed; `data/raw/` is git-ignored).

## 2. Station selection

I searched a 5 km radius around five city centres (Delhi, Noida, Gurugram, Ghaziabad, Faridabad) and found **34 unique stations**. The full table is in [`data/stations_coverage.csv`](data/stations_coverage.csv), with a `selected` column.

**Selection rules**
1. Reports PM2.5, and PM10 as well.
2. Still reporting in the last few days of the window.
3. Data history starting before 1 Oct 2026.
4. Regulatory-grade monitors only. Low-cost sensors were excluded, as were stations reporting PM2.5 only.
5. Spread across the five cities.

**Selected stations**

| City | Station | ID |
|---|---|---|
| Delhi | ITO, New Delhi – CPCB | 5613 |
| Delhi | Lodhi Road, New Delhi – IMD | 5634 |
| Delhi | Mandir Marg, New Delhi – DPCC | 6358 |
| Noida | Sector-125 – UPPCB | 5598 |
| Noida | Sector-1 – UPPCB | 6980 |
| Gurugram | Vikas Sadan – HSPCB | 301 |
| Ghaziabad | Sanjay Nagar – UPPCB | 10919 |
| Faridabad | Sector 30 – HSPCB | 10820 |

Nine were selected; Sector 11 was later excluded (see Station decision).
Gurugram has only one qualifying station within 5 km, so it is represented by a single monitor.

**Duplicate sensors:** Seven stations list two sensors per pollutant. The older sensor IDs return no data in this window, so each station has exactly one active sensor per pollutant. The cleaning script picks the sensor with the most readings, and the chosen IDs are recorded in the cleaning log.

## 3. Data completeness

Every sensor has gaps, and the gaps are **missing hours, not blank values**. A null check on the raw data would report zero missing values, which is misleading.

| Station | PM2.5 hours present | PM10 hours present |
|---|---|---|
| Sanjay Nagar (10919) | 88.6% | 89.0% |
| Lodhi Road (5634) | 88.2% | 87.0% |
| Mandir Marg (6358) | 87.6% | 86.5% |
| Sector-1 Noida (6980) | 87.4% | 87.0% |
| Sector-125 Noida (5598) | 85.4% | 83.5% |
| Faridabad Sector 11 (10908) | 81.7% | 81.6% |
| Faridabad Sector 30 (10820) | 81.4% | 81.5% |
| Vikas Sadan (301) | 80.9% | 81.0% |
| ITO (5613) | 70.9% | 63.6% |

*Percentages are of the roughly 1,584 hours in the window.*

**Daily average rule:** A day counts only if it has at least 16 valid hours, following CPCB's National AQI rule, which requires at least 16 hours of data in a 24-hour window to compute a pollutant sub-index ([source](https://ies.gov.in/arthapedia/concept/national-air-quality-index)).

## 4. Data cleaning (`clean.py`)

Cleaning decisions are rule-based and logged. Suspicious hours are **flagged, not deleted**; the original values stay in the data, and flagged hours are excluded only from averages.

| Rule | Flag | Why |
|---|---|---|
| PM2.5 > 1.2 × PM10 in the same hour | `flag_inconsistent` | PM10 includes PM2.5, so this is physically inconsistent. The 1.2 tolerance avoids flagging ordinary measurement noise. |
| PM2.5 > 300 with PM10 missing | `flag_unverified` | Cannot be cross-checked. Several stations show the same extreme value (such as 992) on different dates, which looks like a sensor ceiling. |
| PM2.5 > 4 × its 7-hour rolling median and > 200 | `flag_spike` | Catches isolated spikes. Tested so that it does not flag the 8–9 Nov buildup. |
| Same value for 6 or more consecutive hours (value ≥ 50), either pollutant | `flag_stuck` | Frozen sensor or logger. Missing hours break a run. |

**Why 6 hours for stuck readings:** at Vikas Sadan, short repeats of 3–5 hours were common (22 PM2.5 runs), while runs of 6 or more hours were fewer but accounted for most of the repeated hours (7 runs, 111 hours), including multi-day freezes. A threshold of 3 would flag too much natural repetition.

**Cleaning log** (full file: [`data/clean/cleaning_log.csv`](data/clean/cleaning_log.csv))

| Station | Hours kept | Excluded from means | Share excluded |
|---|---|---|---|
| Vikas Sadan (301) | 1,284 | 116 | 9.0% |
| Sector-125 (5598) | 1,359 | 32 | 2.4% |
| ITO (5613) | 1,124 | 13 | 1.2% |
| Lodhi Road (5634) | 1,398 | 4 | 0.3% |
| Mandir Marg (6358) | 1,387 | 0 | 0.0% |
| Sector-1 (6980) | 1,396 | 6 | 0.4% |
| Faridabad 30 (10820) | 1,303 | 26 | 2.0% |
| Faridabad 11 (10908) | 1,294 | 286 | 22.1% |
| Sanjay Nagar (10919) | 1,415 | 0 | 0.0% |
| **Total** | **11,960** | **483** | **4.0%** |

Exclusion is applied to the whole station-hour, even when only one pollutant is faulty. This is conservative on purpose.

## 5. Station decision

After applying the cleaning rules and the 16-hour daily rule, I counted valid days per station
(66 days in the window). The 60% threshold was set before the results were examined.

| Station | City | Valid days | % of 66 | Decision |
|---|---|---|---|---|
| Sector 11 | Faridabad | 35 | 53.0% | **Excluded** (below 60%) |
| ITO | Delhi | 43 | 65.2% | Kept (lowest coverage of those kept) |
| Vikas Sadan | Gurugram | 48 | 72.7% | Kept |
| Sector 30 | Faridabad | 50 | 75.8% | Kept |
| Sector-125 | Noida | 57 | 86.4% | Kept |
| Mandir Marg | Delhi | 57 | 86.4% | Kept |
| Sector-1 | Noida | 57 | 86.4% | Kept |
| Lodhi Road | Delhi | 58 | 87.9% | Kept |
| Sanjay Nagar | Ghaziabad | 59 | 89.4% | Kept |

Excluded stations are flagged with `in_analysis = 0` in the `stations` table rather than deleted,
so the raw data stays available. Full record: `data/station_validity.csv`.

## 6. Data-quality observations

- **Gurugram (Vikas Sadan):** Both PM2.5 and PM10 freeze for exactly the same hours (for example, 18 hours on 7 Oct). Two separate sensors cannot coincide like that, so the fault is likely in the station's logger or data transmission, not in the measurement itself.
- **Faridabad Sector 11:** 31 runs of identical readings (6–18 hours each, 22% of its data). Runs do not start at a fixed time of day, but 68% begin between 18:00 and 01:00. The cause is unknown, so these hours are excluded from averages.
- **Night of 8–9 Nov:** A sharp PM2.5 and PM10 peak appears at several stations (Sector-1, Sector-125 and Vikas Sadan). It builds and decays over several hours, which is consistent with a real event, so these hours were kept.
- **Single-reading faults:** Isolated readings such as 774 µg/m³ at Vikas Sadan on 3 Oct, where PM10 is missing and neighbouring hours are far lower, are flagged as unverified.

## 7. Known limitations

- A near-flat sensor that drifts slightly (for example Faridabad Sector 30 around 30–31 Oct, PM2.5 near 40) is not caught by the exact-repeat rule.
- Thresholds (1.2×, 4×, 6 hours) are chosen from the data I inspected, not from a formal calibration. A sensitivity check is planned.
- Gurugram is represented by one station only.
- Coverage differs between stations, so city-level comparisons should be read alongside the valid-days count.
- CPCB excludes PM readings above ~1,000 µg/m³ at source, so very high hours can appear as gaps. Some hours flagged as unverified may therefore be real extreme readings; the impact is reported as a sensitivity check.

## 8. Repository structure

```
├── fetch_data.py          # fetch_station(): API client with retry
├── find_stations.py       # search stations near city centres -> coverage table
├── fetch_bulk.py          # hourly PM2.5/PM10 for the selected stations
├── clean.py               # quality flags + cleaning log
├── tests/test_fetch.py    # checks fetch_station respects its date range
├── Notebooks/             # exploration of a one-day sample
├── data/
│   ├── stations_coverage.csv
│   └── clean/             # hourly.csv, cleaning_log.csv
└── requirements.txt
```

## 9. How to reproduce

```bash
pip install -r requirements.txt
```
1. Create a `.env` file containing your OpenAQ API key (OPENAQ_API_KEY=your_key). It is git-ignored.
2. Run in order: `python find_stations.py` → `python fetch_bulk.py` → `python clean.py`
3. Tests: `pytest tests/` (calls the live API, takes about 30 seconds).

## Roadmap

- [x] API client with retry and tested date handling
- [x] Station discovery and selection
- [x] Hourly data for 9 stations
- [x] Cleaning rules, quality flags and cleaning log
- [x] Load into MySQL (`stations`, `readings_hourly`)
- [ ] SQL analysis (daily means with the 16-hour rule, station rankings, rolling averages, month-over-month change, weekday vs weekend)
- [ ] Dashboard
- [ ] Findings with numbers
- [ ] Sensitivity check on cleaning thresholds
