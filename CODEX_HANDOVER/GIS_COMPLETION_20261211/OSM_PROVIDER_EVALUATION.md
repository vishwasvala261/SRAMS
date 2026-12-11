# OSM Road Feature Provider Evaluation — 2026-12-11

## Finding

**Conditional technical selection: overpass.ch hosted Overpass API.** Its documented `/v1/<KEY>/interpreter` accepts Overpass QL and returns OSM feature elements, so the current bounded road queries can use actual tagged road ways and geometry. The implementation also uses its documented keyed Nominatim search endpoint for place resolution when that key is configured, avoiding the public Nominatim endpoint in that mode. It is not yet operational in SRAMS: no key is configured, no road geometry request was live-tested through it, and its terms say commercial/business production use needs a paid plan. Use the `GIS_OSM_HOSTED_API_KEY` server-side setting. Do not put the key in frontend code or share it in chat.

Official docs: [overpass.ch API documentation](https://overpass.ch/docs), [pricing and quotas](https://overpass.ch/pricing), [terms](https://overpass.ch/legal/terms), and [service status](https://overpass.ch/status).

## Capability comparison

| Capability | overpass.ch hosted Overpass | Geoapify Places / Routing | LocationIQ Routing / Matching |
|---|---|---|---|
| India coverage | Documented full-planet OSM database; India feature responses not live-tested | Place/route coverage is product dependent; no arbitrary road-feature query established | Routing product documentation; India feature coverage not established |
| Road-name query | Supported via Overpass QL `way[highway][name~...]`; live key-gated test pending | Places is categorized POI search, not arbitrary road-way search | Directions/nearest/matching are route or coordinate based |
| NH reference query | Supported via `way[highway][ref~...]`; live key-gated test pending | Not established as arbitrary road-feature retrieval | Not established |
| BBox road features | Supported via Overpass QL bbox selectors | Places supports rectangular filters for categorized places, not road inventory | No arbitrary bbox feature query documented |
| Actual line geometry | Overpass way geometry can be requested with `out geom` | Routes return line geometry only between supplied waypoints | Routing/matching produces routes or matched GPS paths |
| GeoJSON | Overpass JSON elements; current SRAMS normalizer emits GeoJSON | Places may return GeoJSON; route GeoJSON is a calculated path | Response products are routing/matching formats |
| Authentication | API key required in URL path | API key required | Access token required |
| Published limits/pricing | Free evaluation tier: 10,000 Overpass queries/month, 30/minute, one parallel query, 60 s / 256 MiB; 100,000 geocoding requests/month included; paid Small listed CHF 19/month, Medium CHF 59/month, Large CHF 149/month at review time; no standard-plan SLA | Product-specific quotas/pricing; not evaluated as a road feature API | Product-specific limits/pricing; not evaluated as a road feature API |
| Production rights | Free tier is for personal/educational/nonprofit evaluation; business/production use requires paid plan per current pricing FAQ | Requires product and account terms review | Requires product and account terms review |
| Attribution/licensing | OSM ODbL; show “© OpenStreetMap contributors”; derived database share-alike may apply | OSM attribution/ODbL obligations depend on source/product terms | OSM attribution/ODbL obligations depend on product terms |
| Live status | `https://overpass.ch/health` returned 200 through public health endpoint; feature calls not tested without key | Not live-tested | Not live-tested |

Docs: [Geoapify Places](https://apidocs.geoapify.com/docs/places/places/), [Geoapify Routing](https://apidocs.geoapify.com/docs/routing/), [LocationIQ Routing API](https://docs.locationiq.com/docs/routing-api). Routing and POI search are not substitutes for arbitrary road-way retrieval. MapTiler's [Tiles API](https://docs.maptiler.com/cloud/api/tiles/) serves vector tiles; that is useful for visualization but not a documented server-side arbitrary OSM road-feature query returning full features for this SRAMS API contract.

## Live diagnostics

- DNS for `overpass-api.de`, `api.overpass.ch`, and the India LGD API resolved successfully.
- `https://api.overpass.ch/healthz`: HTTP 200 in about 1.46 s. This proves service health only, not feature retrieval.
- One tiny read-only Pune bbox query to `https://overpass-api.de/api/interpreter` returned `ReadTimeout` after about 15.8 s. DNS resolution had succeeded; this does not distinguish provider load, query execution, intermediary network behavior or server timeout.
- Prior handover records six road discovery calls timing out. No nationwide query was run.
- Public Nominatim has a one-request-per-second maximum and requires an identifying User-Agent, attribution, cache and switchability; it is not suitable as an unbounded autocomplete service. [Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/).

## Six required feature tests

| Test | Result |
|---|---|
| Pune road-name search | Blocked: hosted key absent; previous public Overpass timeouts |
| Mumbai road-name search | Blocked: hosted key absent |
| Nagpur road-name search | Blocked: hosted key absent |
| NH 48 search | Blocked: hosted key absent |
| MG Road Mumbai | Blocked: hosted key absent |
| Pune bounded viewport geometry | Blocked: hosted key absent; the fresh public bbox attempt timed out |

No 200/empty response, geocoder result, map tile, routing geometry or health check is counted as a successful road-feature test.

## Implementation status and next dependency

The backend now selects overpass.ch for both place geocoding and road features when `GIS_OSM_HOSTED_API_KEY` is configured. The API key remains server-side. The public Overpass/Nominatim path is used only when `GIS_OSM_PUBLIC_OVERPASS_FALLBACK_ENABLED=true`; default is false. Existing request bounds, geometry validation, caching, attribution, and no-persistence behavior are retained. Do not claim the six acceptance tests or nationwide road readiness until real line features are retrieved for those cases.

User action: create an overpass.ch account/API key using the [official docs](https://overpass.ch/docs), choose a paid plan before business/production use per current [pricing/terms](https://overpass.ch/pricing), then set `GIS_OSM_HOSTED_API_KEY` in the existing server environment. Never put the key in source files.
