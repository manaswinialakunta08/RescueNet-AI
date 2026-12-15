# RescueNet-AI — Phase 3: River Discharge Exploratory Data Analysis (EDA)

> **EDA Script & Summary:** [`03_eda.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/river_discharge/03_eda.py), [`03_eda_summary.json`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/03_eda_summary.json), [`03_eda_monthly_stats.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/03_eda_monthly_stats.csv), [`03_eda_yearly_stats.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/03_eda_yearly_stats.csv)

---

## 1. Overall & Positive-Only Discharge Statistics

- **All `2,120` rows:** `mean = 1.1750 m3/s`, `std = 12.7072 m3/s`, `variance = 161.4739`, `min = 0.0`, `Q25 = Q50 = Q75 = 0.0`, `IQR = 0.0`, `max = 275.6250 m3/s`, `skewness = 15.61`.
- **Positive-only subset (`n = 50`, `2.36%` of rows):** `mean = 49.8216 m3/s`, `std = 67.1551 m3/s`, `min = 1.0076 m3/s`, `Q25 = 5.1860 m3/s`, `median = 23.3717 m3/s`, `Q75 = 60.4899 m3/s`, `max = 275.6250 m3/s`, `skewness = 2.09`.

![Overall Discharge Distribution](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/figures/01_discharge_distribution.png)

---

## 2. Station Differences & Spatial Sparsity

- Five of six stations either represent monthly snapshots (`MANDALAPADU`, `MANGAPET`, `PRODDATUR`, `BUTARAM` — median interval `31 days`) or never observed non-zero discharge (`VARDHAMANKOT` — `1,033` zeros, `PRODDATUR` — `34` zeros, `BUTARAM` — `13` zeros).
- `BAYYARAM` (`977` rows, `MAHABUBABAD`, Munneru tributary of Krishna) accounts for **`44 / 50` (`88%`)** of all positive discharge days and reaches **`275.625 m3/s`**. `MANGAPET` (`5` positive days, max `3.005 m3/s`) and `MANDALAPADU` (`1` positive day, `6.203 m3/s`) never recorded consecutive-day flows.

![Station Comparison](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/figures/02_station_comparison.png)

---

## 3. Temporal, Seasonal & Missing-Gap Patterns

- **Missing-Not-At-Random (MNAR) Monsoon Gaps:** In `BAYYARAM`, dry months (Jan–May, Nov–Dec) have `90–155` records per month across years and `0` flows (except March 2008), whereas peak SW Monsoon **July** has only **`3` total observations across 2003–2008** (`bay_obs = 3`, all `3` positive in Jul 27–29, 2004). June 30 -> Jul/Aug multi-week gaps precede major monsoon pulses in `2004` (`27 d`), `2005` (`68 d`), and `2006` (`69 d`). Almost all of `2007` is missing (`367 d` gap, only `27` Feb 2007 days recorded).
- **Yearly Coverage (`2003–2008`):** `2003` (`541` obs, `0` positive), `2004` (`642` obs, `5` pos, max `24.28 m3/s`), `2005` (`572` obs, `24` pos, max `275.625 m3/s`), `2006` (`305` obs, `19` pos, max `274.909 m3/s`), `2007` (`27` obs, `0` pos), `2008` (`33` obs through Mar 31, `2` pos in March: `198.40` & `51.39 m3/s`).
- **Seasonal Breakdown (`BAYYARAM`):**
  - `SW_Monsoon_Jun_Sep` (`n = 183`): `34` positive days, `mean = 11.810 m3/s`, `max = 275.625 m3/s`.
  - `NE_Monsoon_Oct_Dec` (`n = 222`): `8` positive days, `mean = 0.285 m3/s`, `max = 31.500 m3/s`.
  - `Summer_Mar_May` (`n = 368`): `2` positive days (strictly `2008-03-24/25`, unverified off-season spike `198.40 m3/s`).
  - `Winter_Jan_Feb` (`n = 204`): `0` positive days (`100%` zero).

![BAYYARAM Time Series and Gaps](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/figures/03_bayyaram_timeseries_and_gaps.png)
![Monthly and Yearly Coverage](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/figures/04_monthly_and_yearly_coverage.png)

---

## 4. Daily Variation (`ΔQ`) & Numerical Correlations (`BAYYARAM`)

- Across `956` consecutive 1-day intervals (`days_since_prev_obs == 1`), only **`34` pairs (`3.56%`)** show non-zero day-to-day change `ΔQ = Q(t) - Q(t-1)`: range **`-147.01 m3/s`** to **`+198.40 m3/s`**, `std = 10.42 m3/s`.
- Lag-1 Pearson correlation (`Q(t)` vs `Q(t-1)` across consecutive days): **`r = 0.7958`** (`0.2986` correlation with `ΔQ`; `-0.3404` correlation of `ΔQ` with `Q(t-1)`, indicating flow recession following peaks).
- *Note:* High-discharge pulses are **not** labeled as flood events because no verified flood labels or official threshold levels exist in this dataset.

![Daily Variation and Correlations](file:///c:/Users/ASUS/RescueNet-AI/reports/river_discharge/figures/05_daily_variation_and_correlations.png)
