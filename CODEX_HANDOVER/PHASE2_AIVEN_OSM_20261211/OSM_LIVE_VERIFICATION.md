# OSM Live Road Verification — 2026-12-11

## Result

**Live provider verification: PASS for all six required bounded queries.** Calls used the hosted overpass.ch provider through the SRAMS discovery service with the configured key. The key is server-side and is not recorded here. These tests demonstrate real feature retrieval in the named test areas; they do not establish nationwide operational capacity or production-plan entitlement.

| Test | HTTP / elapsed | Features and geometry | Evidence |
|---|---:|---|---|
| Pune — `FC Road Pune` | 200 / ~1.48 s | 1 `LineString` | Name/ref query matched; `Off FC Road`, `residential`, `way/667524678` |
| Mumbai — `Marine Drive Mumbai` | 200 / ~2.67 s | 24 `LineString`s | Exact road-name matches; `Marine Drive`, `primary`; multiple OSM way IDs |
| Nagpur — `Wardha Road Nagpur` | 200 / ~2.65 s | 13 `LineString`s | Name match; `Wardha Road` / `Wardha Road Flyover`; mainly `tertiary`/`trunk`; includes `NH47` |
| Highway reference — `NH 48 Pune` | 200 / ~2.77 s | 6 `LineString`s | Reference normalized/matched as `NH48`; `trunk`; includes `way/780116217` |
| Mumbai — `MG Road Mumbai` | 200 / ~2.21 s | 1 `LineString` | `MG road`, `residential`, `way/1154178666` |
| Pune bounded viewport — `(73.86,18.51,73.87,18.52)` | 200 / ~2.00 s | 100 `LineString`s | Coordinates were valid and within India bounds |

The six responses contained actual road geometry, source IDs and OSM attribution (`© OpenStreetMap contributors`). The OSM data timestamp returned by the provider was `2026-12-11T02:42:18Z`. Responses were temporary previews: `srams_assets_created=false`; no SRAMS road assets were created or persisted. No nationwide or bulk query was performed.

## Defect fixed before these runs

The road-name Overpass QL built name and reference selectors as sequential sets, so the later set replaced the earlier one. It now unions both selectors. Search normalization now preserves road tokens while removing locality tokens and recognizes reference forms such as `NH48`, `NH 48`, and `NH-48`. Tests were added for the query union and normalization behavior.

## Tests and usage constraints

- Focused tests: `test_osm_road_discovery.py` and `test_config_env.py` — **17 passed**.
- Full backend suite after the OSM changes: **exit 0**, all progress reached 100%; current collection count is **205**. No failures or skips were reported in the run output.
- Service calls were bounded; no load test was made.
- Current provider documentation lists Free at 10,000 requests/month, 30/minute, one parallel query, 60-second maximum query time and 256 MiB maximum memory, with no commercial use. Paid plans include commercial use. Confirm the account’s actual subscription before production use. [Current pricing/limits](https://overpass.ch/pricing) · [Terms](https://overpass.ch/legal/terms) · [API docs](https://overpass.ch/docs).

## Status boundary

Live road feature retrieval is verified for these six queries. React/Leaflet rendering was **not browser-verified**; see `GIS_FRONTEND_VERIFICATION.md`. No Aiven database operation is implied by these API tests.
