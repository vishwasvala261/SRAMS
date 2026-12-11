# SRAMS Geographic Data Source Strategy

Date: 2026-12-11 (Asia/Kolkata)  
Scope: source roles and onboarding rules for nationwide boundaries, identifiers, roads, basemaps and geocoding. This is a strategy; no dataset was downloaded or imported in this task.

## Source selection principles

1. Keep boundary, identifier, road asset, basemap, geocoding and routing providers separate.
2. Record provider, exact dataset/version/date, URL, owner, geographic scope, format/CRS, license/terms, attribution, accuracy/limitations, verification state and import batch for every imported feature.
3. An official-looking name or web page is not proof that the dataset is official or licensed for SRAMS. Mark the source verified only after the owner and terms are checked for the actual files/API.
4. Preserve missing codes as null. Never infer an LGD code, road authority, road ID, geometry, or completeness from a name.
5. Store source identifiers in a namespaced mapping and preserve stable SRAMS IDs separately.

## Source register

| Source class | Candidate / role | Use and controls | Current SRAMS evidence |
|---|---|---|---|
| Administrative identifiers and local-government hierarchy | Ministry of Panchayati Raj Local Government Directory (LGD), with monthly Open Government Data platform resources | Use LGD codes and region relationships where present and verified. Consume versioned downloads/API; retain source date and change history. LGD covers multiple land-region and local-government types, so map its types to SRAMS types without fixed depth. Do not treat an LGD code as geometry. | Backend has LGD lookup/fallback services, but active Aiven contains only three Pune/Maharashtra boundary rows; nationwide IDs are not loaded. Ministry describes LGD as assigning unique location codes and maintaining the directory ([Ministry of Panchayati Raj LGD](https://panchayat.gov.in/lgd/)). OGD describes monthly updated LGD resources ([LGD data catalog](https://data.gov.in/catalog/local-government-directory-lgd)). |
| Administrative boundary geometry | Survey of India Online Maps / Administrative Boundary Database | Candidate for state, district and subdistrict/taluk boundary geometry. Confirm download access, exact product/version, terms, CRS, scale, positional accuracy and display/reuse rights for the selected product before ingestion. Join to LGD only through verified codes or an explicit reviewed mapping. | No nationwide Survey of India boundary dataset is loaded in Aiven. SoI portal describes country coverage up to taluk/subdistrict level; dataset availability/terms are product-specific ([SoI Online Maps](https://onlinemaps.surveyofindia.gov.in/AboutPortal.aspx), [SoI portal FAQs](https://onlinemaps.surveyofindia.gov.in/FAQs.aspx)). |
| Road geometry / candidate road inventory | OpenStreetMap extracts and OSM-derived road data | Use for candidate centerlines and source tags, not an authoritative municipal inventory. Preserve OSM way/version/timestamp, extract timestamp, region and license attribution. Review ODbL obligations for any redistributed database/derived database. Avoid direct bulk use of public community endpoints as production infrastructure. | Existing ingestion supports PBF/OSM; Aiven currently has zero road rows. OSM data is under ODbL and requires attribution with a link to its copyright/license page ([OSM copyright and license](https://www.openstreetmap.org/copyright?locale=en-GB), [OSM attribution guidance](https://osmfoundation.org/wiki/Attribution_Guidelines)). |
| National/state roads and managed-asset inventories | MoRTH/NHAI, state Public Works Departments, state road authorities, PMGSY/rural-road authorities | Obtain datasets/API access and terms directly from the responsible owner. Use verified road codes and maintenance jurisdiction when supplied. Record whether the source represents centerlines, sanctioned roads, completed roads, assets or maintenance responsibility; these are not interchangeable. Reconcile OSM and authority sources as separate provenance, not silent overwrites. | No such road authority dataset is present in Aiven. No provider access or license was verified in this audit. |
| Municipal/local roads | Municipal corporation/council, development authority or verified local-body GIS | Request versioned centerline/inventory with authority, ward/region keys, update date, CRS, license and known completeness. Validate boundaries and road IDs with the issuing body. Do not generalize a Pune pilot dataset as national coverage. | Existing packaged verified municipal boundary catalog contains Pune PMC only; Aiven has boundary rows but no local road records. |
| Basemap tiles | Current Leaflet GIS base layer: OpenStreetMap tile endpoint; configured MapTiler fallback | Use for cartographic context only. Keep keys in environment configuration, attribution visible, caching and rate limits bounded. Confirm provider terms and service limits for production traffic. | The code has OSM/MapTiler tile configuration. Basemap roads are not SRAMS road assets. |
| Geocoding / reverse geocoding / routing | Provider-adapter interface; provider chosen only after access/terms and operational review | Return candidates with provider, confidence, timestamp and attribution. Cache within terms, handle 429/5xx/timeouts, and keep geocoder results advisory. Never create an authoritative region or road asset solely from a geocoder response. | The inspected GIS routes have region/road database search and nearest-road matching, but no common forward/reverse geocoding API contract. Directory lookup is a separate service. |

## Source registry contract

The application should maintain a registry record (future migration required) with:

- `source_id`, provider, dataset name, source URL, dataset identifier/version and fetched timestamp.
- Data owner and support contact when published.
- Geographic coverage and supported entity types.
- License/terms URL, permitted use, attribution text, redistribution/derivative constraints, and legal review state.
- Format, CRS, expected coordinate order, accuracy/scale, source update cadence and known limitations.
- Import status, verification state, checksum, importer version and associated batch IDs.
- Operational controls: authentication method, rate limit, timeout, retry/backoff and retention rules (without storing credentials in the registry).

The existing `gis_import_batches` records per-run import details, while source mappings and road source rows preserve provenance. These do not replace a reusable source catalog; a migration plan is required before persisting the complete registry in Aiven.

## Reconciliation and quality rules

- LGD identifiers and Survey of India boundary geometry serve different purposes; associate only through confirmed IDs or a reviewed crosswalk.
- Do not resolve conflicting local administrative names by string equality alone. Preserve alternate names/source labels and review unresolved collisions.
- Keep OSM way IDs as external provenance, never as SRAMS segment primary keys.
- Match road authority identifiers only when the owner and identifier semantics are documented; do not assume a route number is globally unique.
- Keep multiple source records when attributes differ. Resolve ownership/status conflicts with explicit authority rules and audit history.
- Validate geometry type, topology, coordinate bounds, CRS, region containment, duplicates, stable IDs, and source timestamps before promotion.
- Distinguish `NOT_IMPORTED`, `IMPORTED`, `PARTIAL`, `VERIFIED`, `ACTIVE`, `OUTDATED` and `INCOMPLETE`; a boundary or basemap does not establish road coverage.

## Import workflow and authorization

For each source/batch: validate source identity and license → verify checksum/version/CRS → inspect and validate geometry → map verified administrative IDs → deduplicate without name-only identity → create stable SRAMS IDs and source mappings → segment with metric limits → produce a dry-run report → require explicit Aiven import authorization → transact where feasible → record batch and quality counts → verify resulting rows and coverage.

Use small licensed fixtures in isolated SQLite tests. Do not fetch or import nationwide data into Aiven under this strategy. Live Aiven currently contains no road segments; migration 015 and corridor backfill cannot provide road data. Local GIS datasets must not be copied to Aiven without separate approval.

## Evidence and next action

- Inspected current OSM/PBF importer, staging/promoter pipeline, source mapping/batch models, current map tile provider, fallback directory and live Aiven table inventory.
- External source review used official Ministry of Panchayati Raj, Open Government Data, Survey of India and OpenStreetMap Foundation/publication pages linked above. Terms must still be reviewed for each exact dataset/API before use.
- Next: implement a `gis_data_sources` registry design and import manifest in isolated code/tests; prepare its DDL as approval-gated before any Aiven persistence.
