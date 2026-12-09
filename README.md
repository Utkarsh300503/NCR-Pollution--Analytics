# NCR Air Quality Analytics

An end-to-end analytics pipeline on real PM2.5 and PM10 data from eight analysed stations across Delhi NCR (Delhi, Noida, Gurugram, Ghaziabad, Faridabad), covering **1 Oct – 5 Dec 2026**.

**Business question:** Where and when is NCR air quality worst, and how much can we trust the sensor data behind that answer?

**Live dashboard:** [NCR Air Quality Dashboard (Tableau Public)](https://public.tableau.com/app/profile/utkarsh.tiwari3651/viz/Ncr-analytics/NCRAirQualityDashboard)


## Project Architecture

[![Architecture Diagram](https://gitdiagram.com/utkarsh300503/ncr-pollution--analytics/diagram.png)](https://gitdiagram.com/utkarsh300503/ncr-pollution--analytics)

**Pipeline:** OpenAQ API → Python (fetch, clean, flag) → MySQL → SQL analysis → Tableau dashboard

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

**Analysed stations**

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

Nine were selected; Faridabad Sector 11 (10908) was later excluded (see [Station decision](#5-station-decision)).
Gurugram and Faridabad are each represented by a single monitor.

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

*Percentages are of the roughly 1,584 hours in the window, before cleaning.*

**Daily average rule:** A day counts only if it has at least 16 valid hours, following CPCB's National AQI rule, which requires at least 16 hours of data in a 24-hour window to compute a pollutant sub-index ([source](https://ies.gov.in/arthapedia/concept/national-air-quality-index)).

## 4. Data cleaning (`clean.py`)

Cleaning decisions are rule-based and logged. Suspicious hours are **flagged, not deleted**; the original values stay in the data, and flagged hours are excluded only from averages.

| Rule | Flag | Why |
|---|---|---|
| PM2.5 > 1.2 × PM10 in the same hour | `flag_inconsistent` | PM10 includes PM2.5, so this is physically inconsistent. The 1.2 tolerance avoids flagging ordinary measurement noise. |
| PM2.5 > 300 with PM10 missing | `flag_unverified` | Cannot be cross-checked. Several stations show the same extreme value (such as 992) on different dates, which looks like a sensor ceiling. |
| PM2.5 > 4 × its 7-hour rolling median and > 200 | `flag_spike` | Catches isolated spikes. Tested so that it does not flag the 8–9 Nov buildup. |
| Same value for 6 or more consecutive hours (value ≥ 50), either pollutant | `flag_stuck` | Frozen sensor or logger. Missing hours break a run. |
| Intra-day standard deviation of PM2.5 below 2 µg/m³ on a day with at least 16 usable hours | `flag_flat` | Flat-lined sensor. Slight drift defeats the exact-repeat rule, so this catches what it missed. |

**Why 6 hours for stuck readings:** at Vikas Sadan, short repeats of 3–5 hours were common (22 PM2.5 runs), while runs of 6 or more hours were fewer but accounted for most of the repeated hours (7 runs, 111 hours), including multi-day freezes. A threshold of 3 would flag too much natural repetition.

**Why the flat-sensor rule exists:** the daily trend chart showed Faridabad Sector 30 almost flat at 30–37 µg/m³ for most of October while every other city swung between 50 and 150. On those days its intra-day standard deviation was about 1 µg/m³, against a typical 12–39 µg/m³ at the other stations. The 2 µg/m³ threshold flags **no days at the seven other stations**. This rule was added after inspecting the data, so I report it as such.

**Cleaning log** (full file: [`data/clean/cleaning_log.csv`](data/clean/cleaning_log.csv))

| Station | Hours kept | Excluded from means | Share excluded |
|---|---|---|---|
| Vikas Sadan (301) | 1,284 | 116 | 9.0% |
| Sector-125 (5598) | 1,359 | 32 | 2.4% |
| ITO (5613) | 1,124 | 13 | 1.2% |
| Lodhi Road (5634) | 1,398 | 4 | 0.3% |
| Mandir Marg (6358) | 1,387 | 0 | 0.0% |
| Sector-1 (6980) | 1,396 | 6 | 0.4% |
| Faridabad 30 (10820) | 1,303 | 257 | 19.7% |
| Faridabad 11 (10908) | 1,294 | 533 | 41.2% |
| Sanjay Nagar (10919) | 1,415 | 0 | 0.0% |
| **Total** | **11,960** | **961** | **8.0%** |

Exclusion is applied to the whole station-hour, even when only one pollutant is faulty. This is conservative on purpose.

## 5. Station decision

After applying the cleaning rules and the 16-hour daily rule, I counted valid days per station
(66 days in the window). The 60% threshold was set before the results were examined.
The counts come from [`sql/06_station_validity.sql`](sql/06_station_validity.sql).

| Station | City | Valid days | % of 66 | Decision |
|---|---|---|---|---|
| Sector 11 | Faridabad | 24 | 36.4% | **Excluded** (below 60%) |
| Sector 30 | Faridabad | 40 | 60.6% | Kept (borderline: 0.6 points above the threshold) |
| ITO | Delhi | 43 | 65.2% | Kept |
| Vikas Sadan | Gurugram | 48 | 72.7% | Kept |
| Sector-125 | Noida | 57 | 86.4% | Kept |
| Mandir Marg | Delhi | 57 | 86.4% | Kept |
| Sector-1 | Noida | 57 | 86.4% | Kept |
| Lodhi Road | Delhi | 58 | 87.9% | Kept |
| Sanjay Nagar | Ghaziabad | 59 | 89.4% | Kept |

Excluded stations are flagged with `in_analysis = 0` in the `stations` table rather than deleted,
so the raw data stays available. Full record: [`data/station_validity.csv`](data/station_validity.csv).

## 6. Data-quality observations

- **Gurugram (Vikas Sadan):** Both PM2.5 and PM10 freeze for exactly the same hours (for example, 18 hours on 7 Oct). Two separate sensors cannot coincide like that, so the fault is likely in the station's logger or data transmission, not in the measurement itself.
- **Faridabad Sector 11:** 31 runs of identical readings (6–18 hours each) plus flat-sensor days, so 41% of its station-hours are excluded. Runs do not start at a fixed time of day, but 68% begin between 18:00 and 01:00. The cause is unknown.
- **Faridabad Sector 30:** 10 days flagged as flat-lined (see the flat-sensor rule above). Its remaining October data is lower-confidence.
- **Night of 8–9 Nov:** A sharp PM2.5 and PM10 peak appears at several stations (Sector-1, Sector-125 and Vikas Sadan). It builds and decays over several hours, which is consistent with a real event, so these hours were kept.
- **Single-reading faults:** Isolated readings such as 774 µg/m³ at Vikas Sadan on 3 Oct, where PM10 is missing and neighbouring hours are far lower, are flagged as unverified.

## 7. Findings

All figures use the cleaned data (8 analysed stations, 419 valid station-days). Queries: [`sql/05_analysis.sql`](sql/05_analysis.sql).

1. **PM2.5 exceeded India's 24-hour standard of 60 µg/m³ on 81% of valid station-days** (341 of 419).
   By station, the share ranges from 62% (Lodhi Road) to 93% (Noida Sector-125).
2. **November was the worst month in every city.** Average PM2.5: Delhi 150.6, Ghaziabad 117.7,
   Gurugram 117.2, Noida 110.2, Faridabad 105.4 µg/m³ (October: 33–84).
   December covers 5 days only. Faridabad's October value (33.1, 11 station-days) is low-confidence:
   it is what remains of Sector 30 after the flat-sensor rule.
3. **12 Nov was the worst regional day** (201.5 µg/m³ across 7 stations), ahead of 8 Nov (185.9).
   ITO rose from 231.5 to 353.7 µg/m³ between 11 and 12 Nov.
4. **Daily cycle:** PM2.5 peaks at 22:00 (123.5 µg/m³) with a second peak at 08:00 (119.9),
   and is lowest at 15:00 (71.9).
5. **No consistent weekday/weekend effect.** The weekend minus weekday difference is +7.2 (Delhi),
   +23.2 (Faridabad), −9.5 (Ghaziabad), −5.4 (Gurugram) and −0.2 µg/m³ (Noida). Weekend samples are small
   (9–42 station-days per city), so I do not read this as an effect.
6. **Sensitivity check (8–9 Nov):** daily means at five station-days change by 30–162 µg/m³ depending on
   whether `flag_unverified` hours are kept (for example, Lodhi Road on 9 Nov: 90.4 strict vs 252.2 lenient).
   Two of the strict values rest on fewer than 16 hours (ITO 9 Nov: 6 hours; Lodhi Road 9 Nov: 15 hours).
   The Diwali-period peak is therefore understated or uncertain at stations where PM10 dropped out,
   which is consistent with CPCB excluding readings above ~1,000 µg/m³. Other findings are not affected.

**Dashboard:** the [Tableau Public dashboard](https://public.tableau.com/app/profile/utkarsh.tiwari3651/viz/Ncr-analytics/NCRAirQualityDashboard)
shows city and station comparisons, the daily trend against the 60 µg/m³ standard, the hour-of-day profile,
and the strict-versus-lenient cleaning comparison. Its source data is in [`data/dashboard/`](data/dashboard/).

## 8. Known limitations

- The flat-sensor rule catches only days with an intra-day standard deviation below 2 µg/m³. A sensor that is
  flat at a slightly higher variance would not be caught, so Faridabad Sector 30's remaining October data stays lower-confidence.
- Thresholds (1.2×, 4×, 6 hours, 2 µg/m³) are chosen from the data I inspected, not from a formal calibration.
  The sensitivity check varies only the `flag_unverified` rule; the other thresholds were not varied.
- Gurugram and Faridabad are each represented by one station.
- Coverage differs between stations, so city-level comparisons should be read alongside the valid-days count.
- CPCB excludes PM readings above ~1,000 µg/m³ at source, so very high hours can appear as gaps. Some hours flagged as unverified may therefore be real extreme readings (finding 6 quantifies the impact).
- The window is 66 days, with only 5 days in December.

## 9. Repository structure

```
├── fetch_data.py          # fetch_station(): API client with retry
├── find_stations.py       # search stations near city centres -> coverage table
├── fetch_bulk.py          # hourly PM2.5/PM10 for the selected stations
├── clean.py               # quality flags + cleaning log
├── load_mysql.py          # loads cleaned data into MySQL
├── sql/                   # schema, validation, views, station decision, analysis queries
├── tests/test_fetch.py    # checks fetch_station respects its date range
├── Notebooks/             # exploration of a one-day sample
├── data/
│   ├── stations_coverage.csv
│   ├── station_validity.csv
│   ├── clean/             # hourly.csv, cleaning_log.csv
│   └── dashboard/         # CSVs behind the Tableau dashboard
└── requirements.txt
```

## 10. How to reproduce

```bash
pip install -r requirements.txt
```
1. Create a `.env` file with your OpenAQ API key and MySQL credentials (git-ignored):
   `OPENAQ_API_KEY=...`, `DB_USER=...`, `DB_PASSWORD=...`
2. Collect and clean: `python find_stations.py` → `python fetch_bulk.py` → `python clean.py`
3. Load into MySQL: run `sql/01_schema.sql`, then `python load_mysql.py`
4. Run `sql/02_validation.sql` (row counts), `sql/03_views.sql`, then `sql/04_station_decision.sql`
5. Analysis: `sql/05_analysis.sql` and `sql/06_station_validity.sql`
6. Tests: `pytest tests/` (calls the live API, takes about 30 seconds).

## Roadmap

- [x] API client with retry and tested date handling
- [x] Station discovery and selection
- [x] Hourly data for 9 stations
- [x] Cleaning rules, quality flags and cleaning log
- [x] Load into MySQL (`stations`, `readings_hourly`)
- [x] SQL analysis (daily means with the 16-hour rule, station rankings, rolling averages, day-over-day change, weekday vs weekend, hour-of-day profile)
- [x] Dashboard (Tableau Public)
- [x] Findings with numbers
- [x] Sensitivity check on the `flag_unverified` rule

## Tableau Dashboard Preview

The interactive dashboard analyzes PM2.5 pollution patterns across Delhi NCR from October to December 2026.

### Average Daily PM2.5 Concentration by City
![Average Daily PM2.5 by City](data/dashboard/screenshots/city_comparison.png)

### Station PM2.5 Ranking
![Station PM2.5 Ranking](data/dashboard/screenshots/station_ranking.png)

### High Pollution Days
![High Pollution Days](data/dashboard/screenshots/Days_with_PM25_above_60.png)

### Sensitivity Analysis
![Sensitivity Analysis](data/dashboard/screenshots/sensitivity_analysis.png)

### Daily PM2.5 Trend by City
![Daily PM2.5 Trend](data/dashboard/screenshots/pollution_trend.png)

**Explore the interactive dashboard:** [View on Tableau Public](https://public.tableau.com/app/profile/utkarsh.tiwari3651/viz/Ncr-analytics/NCRAirQualityDashboard)