# RescueNet-AI — Dataset 4: Telangana Verified District Boundaries & NDEM 1998–2022 Clipping Report

> **Raw Flood Shapefile (Preserved):** [`NDEM_All_India_Flood_Innundation_1998_to_2022.shp`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/flood_inundation/NDEM_All_India_Flood_Innundation_1998_to_2022.shp/NDEM_All_India_Flood_Innundation_1998_to_2022.shp) (`122,388` WGS84 polygons)
> **Verified 33-District Boundary File:** [`telangana_districts.geojson`](file:///c:/Users/ASUS/RescueNet-AI/data/raw/boundaries/telangana_districts.geojson)
> **Scripts:** [`00_validate_telangana_boundaries.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/flood_inundation/00_validate_telangana_boundaries.py), [`01_ndem_audit.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/flood_inundation/01_ndem_audit.py), [`02_spatial_extraction_and_lookup.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/flood_inundation/02_spatial_extraction_and_lookup.py), [`03_exact_district_clip_and_summary.py`](file:///c:/Users/ASUS/RescueNet-AI/ml/flood_inundation/03_exact_district_clip_and_summary.py)

---

## 1. Telangana Boundary Source Investigation & Independent Verification

1. **Primary Requested Source — TGRAC ArcGIS REST (`https://tgrac.telangana.gov.in/arcgis/rest/services/DLSFolder/Digital_Land_Survey/MapServer`):**
   - Inspected on `2026-12-14` (`tgrac_mapserver.txt`, `tgrac_layer1.txt`). The IIS Web Adaptor returned an offline backend error (`"Application Error — Unable to connect to the remote server"`). `tracgis.telangana.gov.in` failed DNS resolution.
2. **Data{Meet} & `gggodhwani/telangana_boundaries` Rejected as Outdated:**
   - Inspected `gggodhwani_districts.json` (`10` polygons) and Data{Meet} `Census_2011`: both contain ONLY the pre-2016 `10` united-AP districts and miss all post-2016/2019 reorganizations.
3. **Verified 33-District GeoJSON (`gpavanb1/Telangana-Visualisation`, access date `2026-12-14` -> saved as `telangana_districts.geojson`):**
   - **Independent Validation Passed ([`00_boundary_validation_summary.json`](file:///c:/Users/ASUS/RescueNet-AI/reports/flood_inundation/00_boundary_validation_summary.json)):**
     - **Features:** **`33`** `Polygon` records matching all **`33`** unique official Telangana LGD district codes (`501–721`, including `Mulugu` `720` and `Narayanpet` `721`), with official 2021 renames applied (`Warangal Urban -> Hanumakonda`, `Warangal Rural -> Warangal`).
     - **Geometry & Area:** `0` ring closure errors; total calculated area = **`114,939.13 km²`** (+2.55% vs official `112,077 km²` Telangana reference area).
     - **Telemetry Station Cross-Check (`00_station_vs_district_boundary_check.csv`):** **`70 / 71`** stations across Rainfall (`38`), Water Level (`27`), and Discharge (`6`) fall strictly inside the 33 district polygons (the sole outside point is `Nagarjuna Sagar_1` right on the Andhra Pradesh–Telangana Krishna River border dam).

---

## 2. Exact Telangana Clipping of NDEM 1998–2022 Polygons

- **National vs Bounding Box vs Verified Telangana Counts:**
  - National NDEM dataset: **`122,388`** polygons (`100%` `gridcode = 1`, zero dates/depths/districts).
  - Coarse Telangana WGS84 BBox pre-filter: `6,519` candidate polygons (`5,012.95 km²`).
  - **Verified Telangana 33-District Clip ([`03_telangana_clip_summary.json`](file:///c:/Users/ASUS/RescueNet-AI/reports/flood_inundation/03_telangana_clip_summary.json)):** **`1,949` polygons** (`1,025.61 km²`), excluding `4,570` bordering polygons in neighboring states (`~80%` of the coarse bbox area was actually outside Telangana!).
- **Counting Method & Boundary-Crossing Polygons:**
  - **Primary 1-to-1 Count (`primary_polygon_count`):** Assigned by exact polygon centroid containment (`1,932` centroids strictly inside Telangana + `17` state-border straddling polygons assigned to the touched Telangana district) so totals sum cleanly without double counting.
  - **Boundary-Crossing Flag (`crosses_district_boundary`):** **`13`** polygons cross internal district borders; [`03_telangana_district_flood_summary.csv`](file:///c:/Users/ASUS/RescueNet-AI/reports/flood_inundation/03_telangana_district_flood_summary.csv) reports both non-overlapping `primary_polygon_count` and inclusive `inclusive_touch_polygon_count`.

---

## 3. District-Level Flood Footprint Summary (`17` Affected of `33` Districts)

| Rank | District | LGD Code | Primary Polygons | Inclusive Touch Count | Footprint Area (`km²`) | % of District Area | Cross-District |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | `Bhadradri Kothagudem` | 690 | 243 | 245 | **180.83** | 2.570% | 1 |
| 2 | `Mulugu` | 720 | 220 | 223 | **155.06** | 3.719% | 4 |
| 3 | `Mancherial` | 684 | 271 | 272 | **151.24** | 3.849% | 1 |
| 4 | `Jogulamba Gadwal` | 695 | 188 | 188 | **145.36** | 5.633% | 0 |
| 5 | `Jayashankar Bhupalpally` | 687 | 328 | 331 | **123.07** | 4.141% | 3 |
| 6 | `Kumuram Bheem Asifabad` | 699 | 224 | 225 | **96.72** | 2.135% | 1 |
| 7 | `Wanaparthy` | 693 | 80 | 81 | **68.96** | 3.159% | 1 |
| 8 | `Peddapalli` | 682 | 102 | 102 | **40.45** | 1.832% | 1 |
| 9 | `Adilabad` | 501 | 22 | 22 | **32.96** | 0.824% | 0 |
| 10–17 | `Nalgonda` (`104`), `Suryapet` (`89`), `Nagarkurnool` (`59`), `Mahabubabad` (`7`), `Khammam` (`5`), `Sangareddy` (`3`), `Warangal` (`3`), `Karimnagar` (`1`) | — | 271 | — | **30.97** | — | 1 |
| 18–33 | Remaining 16 Districts | — | 0 | 0 | **0.00** | 0.000% | 0 |

- **Verified Telangana Exports:** [`ndem_telangana_verified_districts.geojson`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/flood_inundation/ndem_telangana_verified_districts.geojson), [`ndem_telangana_verified_districts.csv`](file:///c:/Users/ASUS/RescueNet-AI/data/processed/flood_inundation/ndem_telangana_verified_districts.csv).
- *Strict GIS Limitation:* Polygons represent an undated `1998–2022` `gridcode = 1` satellite-derived inundation union. They **cannot** be treated as dated flood-event labels for supervised ML classification.

![Verified 33-District NDEM Clip](file:///c:/Users/ASUS/RescueNet-AI/reports/flood_inundation/figures/02_ndem_telangana_33_districts_clipped.png)
