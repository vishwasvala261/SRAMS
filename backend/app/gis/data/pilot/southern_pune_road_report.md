# SRAMS – Southern Pune 50 Parent Road Pilot Inventory Report

- **Generated At:** `2026-12-10T18:49:18.379917+00:00`
- **Reference Point:** VIT Pune, Bibwewadi (`18.46374, 73.86834`)
- **PMC Boundary Source:** `backend/app/gis/data/pune_pmc_boundary.geojson` (506.905 km²; excludes Cantonments & PCMC)
- **Live Database Impact:** None (100% local offline Overpass + Shapely + temporary SQLite dry-run)

## 1. Summary Breakdown

- **Total Candidates:** 50
- **Matched with OSM Geometry:** 36 (35 complete mapped geometries + 1 `GEOMETRY_INCOMPLETE`)
  - `DUPLICATE_OR_ALIAS`: **3**
  - `GEOMETRY_INCOMPLETE`: **1**
  - `MATCHED_REQUIRES_REVIEW`: **11**
  - `NOT_FOUND`: **11**
  - `OUTSIDE_PMC`: **1**
  - `VERIFIED`: **23**
- **Jurisdiction Distribution:**
  - `PARTIALLY_IN_PMC`: **7**
  - `UNRESOLVED`: **14**
  - `WITHIN_PMC`: **29**

## 2. Lake Town Road Verification (#16)

- **Status:** `VERIFIED` (`WITHIN_PMC`, 100.0% in PMC)
- **Official OSM Name:** `Lake Town Road` (`residential`)
- **OSM Way IDs:** `[161327047, 164928252]` (primary way `164928252`)
- **Length & Continuity:** `1.042 km` (`CONTINUOUS_SINGLE_GRAPH`)
- **Junctions:** `Swami Vivekanand Marg (18.46252, 73.86521)` → `Rajas Socity Road (18.45580, 73.86613)`

## 3. Duplicates and Aliases (`DUPLICATE_OR_ALIAS` — 3)

- **#14 Bibwewadi–Lulla Nagar Road** → Alias/overlap of **#3** (`Prabodhankar Thakare Path (alias of #3 Bibwewadi–Kondhwa Road)`). Duplicate/sub-corridor of Candidate #3 (Prabodhankar Thakare Path), which physically connects Bibwewadi directly to Lulla Nagar Chowk.
- **#31 Katraj Bypass Road** → Alias/overlap of **#5** (`Katraj Bypass Road | Katraj - Kondhwa Road (alias/overlap on #5 / #15 NH548DD)`). In OSM, 'Katraj Bypass Road' is tagged directly on NH548DD ways shared with #5 Katraj–Kondhwa Road (way 436823852) and #15 Katraj–Hadapsar Bypass (way 258281121); western bypass is #6 Katraj–Dehu Rd Bypass.
- **#50 Kondhwa Khurd Road** → Alias/overlap of **#10** (`Kondhwa Main Road (Kondhwa Khurd section alias)`). OSM maps the main north–south spine through Kondhwa Khurd solely as 'Kondhwa Main Road' (#10); local Kondhwa Khurd side streets are Kausar Baugh Rd, Abdul Rashid Khan Rd, Unity Park Rd, and Bramha Estate Rd.

## 4. Unresolved Roads (`NOT_FOUND` — 11)

- **#18 Sitaram Thakare Road** (Bibwewadi–Market Yard): Not found in OSM; likely conflation of Sitaram Abaji Bibve Path (#23 in Bibwewadi) with Prabodhankar Thakare Path (#3) or Minatai Thakre Road (Market Yard/Gultekdi).
- **#22 Ramya Nagri Road** (Ramya Nagri): Ramya Nagri is mapped as a neighborhood/housing cluster in Bibwewadi around Mahesh Society / KK Market / Swami Vivekanand Marg without a named 'Ramya Nagri Road' way in OSM.
- **#27 Gandhi Road** (Ramya Nagri): No 'Gandhi Road' mapped inside Ramya Nagri / Bibwewadi in OSM (Mahatma Gandhi Marg in Camp and Gandhibhavan Rd in Kothrud are unrelated corridors).
- **#28 Chintamani Nagar Road** (Chintamani Nagar): No 'Chintamani Nagar Road' mapped inside Bibwewadi in OSM (similar Chintamani names exist only in Kothrud/Karve Nagar ~6 km northwest).
- **#29 Lower Indira Nagar Road** (Lower Indira Nagar): Lower Indira Nagar is served by KK Market road (#19) and unnamed living streets around Indira Nagar Bus Stop (73.8639, 18.4688); no named 'Lower Indira Nagar Road' exists in OSM.
- **#30 Upper Indira Nagar Road** (Upper Indira Nagar): Upper Indira Nagar is served by Appar Road (#26), Upper Bus Depot Road (#25), Swami Vivekanand Marg (#2), and Sukhasagar Road (#17); no separate road carries 'Upper Indira Nagar Road' in OSM.
- **#33 Balaji Nagar Main Road** (Balaji Nagar): No 'Balaji Nagar Main Road' exists in OSM for Dhankawadi's Balaji Nagar (Balaji Society Road is in Bibwewadi and Balaji Rakhmaji Gayakwad Marg is in central Pune).
- **#36 Ambegaon Main Road** (Ambegaon): No way named 'Ambegaon Main Road' in OSM; nearby mapped arteries include Katraj Ambegaon Khurd Road (#8), Sinhgad Institute Road, and Ambegaon Pathar Road.
- **#46 Kamela Kondhwa Road** (Kondhwa): Kamela is a landmark reference along Kondhwa Main Road (#10) in Kondhwa Khurd; no road in OSM carries the name 'Kamela Kondhwa Road'.
- **#47 Salunkhe Vihar Link Road** (Salunkhe Vihar): No way named 'Salunkhe Vihar Link Road' exists in OSM; nearby connectors include Salunkhe Vihar Road (#12), B G Lonkar Road, and Narayan Annaji Shinde Road.
- **#48 NIBM Office Post Road** (NIBM): No road named 'NIBM Office Post Road' or 'NIBM Post Office Road' exists in OSM near NIBM Road (#11).

## 5. Jurisdiction Uncertainties (`OUTSIDE_PMC` & `PARTIALLY_IN_PMC` — 7)

- **#6 Dehu Road–Katraj Bypass** | Status: `MATCHED_REQUIRES_REVIEW` | Jurisdiction: `PARTIALLY_IN_PMC` (78.9% within PMC, 21.1% outside PMC) | Major NH48 Western Bypass corridor through Katraj–Ambegaon–Narhe–Warje; 78.9% within PMC in South Pune extent, exiting PMC south of New Katraj Tunnel and north into PCMC.
- **#7 Dattanagar–Katraj Ghat Road** | Status: `MATCHED_REQUIRES_REVIEW` | Jurisdiction: `PARTIALLY_IN_PMC` (57.4% within PMC, 42.6% outside PMC) | No single road carries the combined name 'Dattanagar–Katraj Ghat Road' in OSM. Mapped to Katraj Ghat + Old Katraj Tunnel (NH60 south of Katraj Chowk; 57.4% within PMC, 42.6% Pune Rural).
- **#9 Pune–Saswad Road** | Status: `MATCHED_REQUIRES_REVIEW` | Jurisdiction: `PARTIALLY_IN_PMC` (40.3% within PMC, 59.7% outside PMC) | Eastern Pune–Hadapsar–Fursungi–Dive Ghat–Saswad corridor (NH965); only 40.3% within PMC (59.7% extends outside PMC southeast of Fursungi/Dive Ghat).
- **#10 Kondhwa Main Road** | Status: `VERIFIED` | Jurisdiction: `PARTIALLY_IN_PMC` (95.7% within PMC, 4.3% outside PMC) | Primary Kondhwa spine from Lulla Nagar Chowk to Khadi Machine Chowk (95.7% within PMC; minor 4.3% touches Cantonment polygon edge near Lulla Nagar/Wanowrie).
- **#12 Salunkhe Vihar Road** | Status: `VERIFIED` | Jurisdiction: `PARTIALLY_IN_PMC` (88.0% within PMC, 12.0% outside PMC) | Verified 17-way corridor in Salunkhe Vihar (88.0% within PMC; western entrance way 1528684332 clips Cantonment/Wanowadi boundary edge).
- **#13 Lulla Nagar Road** | Status: `MATCHED_REQUIRES_REVIEW` | Jurisdiction: `PARTIALLY_IN_PMC` (31.9% within PMC, 68.1% outside PMC) | No road named 'Lulla Nagar Road' in OSM. Northbound arterial through Lulla Nagar Chowk is 'Kondhwa Marg' (76.6% outside PMC inside Pune Cantonment, excluded by PMC boundary); east–west cross road is Prabodhankar Thakare Path (#3).
- **#49 Bopdev Ghat Road** | Status: `OUTSIDE_PMC` | Jurisdiction: `PARTIALLY_IN_PMC` (25.5% within PMC, 74.5% outside PMC) | Jurisdiction boundary crossing: 74.5% of mapped corridor length (Bopdev Ghat ridge & Saswad section) lies OUTSIDE PMC limits; only the northern 5.2 km Yewalewadi approach falls within PMC.

## 6. Missing or Incomplete Geometry (`GEOMETRY_INCOMPLETE` — 1)

- **#35 Dattanagar Road**: `0.223 km` (way `[436682024]`). Only a single short 0.223 km residential street (way 436682024) carries the name 'Dattanagar Road' in OSM, while the main N–S Dattanagar Chowk corridor (~1.06 km) is tagged under 'Jambhulwadi Road' (#37, alt_name='Datta Nagar Road').

## 7. Matched Roads Requiring Manual Review (`MATCHED_REQUIRES_REVIEW` — 11)

- **#1 Pune–Satara Road (NH 48)** → OSM: `Satara Road` (14.676 km, 52 ways, `WITHIN_PMC` 100.0%): Verified physical Satara Road corridor (Swargate to Katraj Chowk, 100% within PMC), signed NH60 in OSM; NH48 actually follows Katraj–Dehu Road Bypass (#6). Dual-carriageway + flyover OSM ways included.
- **#6 Dehu Road–Katraj Bypass** → OSM: `Katraj - Dehu Road Bypass` (61.088 km, 143 ways, `PARTIALLY_IN_PMC` 78.9%): Major NH48 Western Bypass corridor through Katraj–Ambegaon–Narhe–Warje; 78.9% within PMC in South Pune extent, exiting PMC south of New Katraj Tunnel and north into PCMC.
- **#7 Dattanagar–Katraj Ghat Road** → OSM: `Katraj Ghat` (6.537 km, 9 ways, `PARTIALLY_IN_PMC` 57.4%): No single road carries the combined name 'Dattanagar–Katraj Ghat Road' in OSM. Mapped to Katraj Ghat + Old Katraj Tunnel (NH60 south of Katraj Chowk; 57.4% within PMC, 42.6% Pune Rural).
- **#8 Katraj–Ambegaon BK Road** → OSM: `Katraj Ambegaon Khurd Road` (3.264 km, 8 ways, `WITHIN_PMC` 100.0%): 100% within PMC connecting Katraj Chowk west through Dattanagar/Ambegaon; named 'Ambegaon Khurd Road' in OSM rather than 'Ambegaon BK Road' (requires municipal suffix check).
- **#9 Pune–Saswad Road** → OSM: `Saswad Road (NH 965)` (29.379 km, 46 ways, `PARTIALLY_IN_PMC` 40.3%): Eastern Pune–Hadapsar–Fursungi–Dive Ghat–Saswad corridor (NH965); only 40.3% within PMC (59.7% extends outside PMC southeast of Fursungi/Dive Ghat).
- **#13 Lulla Nagar Road** → OSM: `Kondhwa Marg / Chhatrapati Shivaji Maharaj Flyover (Lulla Nagar)` (5.443 km, 19 ways, `PARTIALLY_IN_PMC` 31.9%): No road named 'Lulla Nagar Road' in OSM. Northbound arterial through Lulla Nagar Chowk is 'Kondhwa Marg' (76.6% outside PMC inside Pune Cantonment, excluded by PMC boundary); east–west cross road is Prabodhankar Thakare Path (#3).
- **#15 Katraj–Hadapsar Bypass Road** → OSM: `NH 548DD (Katraj–Hadapsar Bypass eastern corridor)` (13.19 km, 37 ways, `WITHIN_PMC` 100.0%): Eastern NH548DD trunk bypass extension (100% within PMC) continuing from Undri Pisoli Road (#44) & Katraj–Kondhwa Rd (#5) northeast to Saswad Rd/Hadapsar (NH965). Flagged for overlap consolidation with #5, #31, and #44.
- **#38 Yewalewadi Road** → OSM: `Kamate Nagar Road / unnamed Yewalewadi village connector` (3.139 km, 6 ways, `WITHIN_PMC` 100.0%): Physical corridor connecting Katraj–Kondhwa Rd -> Kamate Nagar -> Yewalewadi settlement (73.8964, 18.4358) -> Saswad–Bopdev–Pune Rd exists continuously in OSM, but southern 0.804 km (ways 1511850903/1511850904) is unnamed and northern part is named 'Kamate Nagar Road'.
- **#39 Gokul Nagar Road** → OSM: `Gokul Nagar Lane Number 3` (0.58 km, 2 ways, `WITHIN_PMC` 100.0%): Mapped in OSM as 'Gokul Nagar Lane Number 3' south off Katraj–Kondhwa Rd (0.580 km); review needed to confirm whether Gokul Nagar Main Spine also encompasses adjacent unnamed/Tilekar lanes.
- **#41 Khadi Machine Chowk Road** → OSM: `Unnamed primary corridor (Khadi Machine Chowk–Yewalewadi connector)` (2.25 km, 4 ways, `WITHIN_PMC` 100.0%): Khadi Machine Chowk (73.8913, 18.4519) is a major junction of #5, #10, #44 and this unnamed 1.2 km divided primary southern spur leading to Saswad–Bopdev–Pune Rd (#49); review whether candidate refers to this unnamed spur or junction complex.
- **#44 Pisoli Road** → OSM: `Undri Pisoli Road` (1.789 km, 9 ways, `WITHIN_PMC` 100.0%): Mapped in OSM as 'Undri Pisoli Road' (9 trunk ways along NH548DD east of Khadi Machine Chowk, 100% within PMC); overlaps NH548DD corridor (#15) and excludes unnamed southern Pisoli village spur (way 436825334).
