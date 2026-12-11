# OSM Environment Configuration — 2026-12-11

## Verification

- Existing external environment file: `<EDI_1>\env\.env`.
- `backend/app/config.py` loads this external file; `Config.from_env()` reported the hosted OSM key as configured without printing its value.
- Selected provider: `overpass.ch`; public Overpass fallback is disabled; discovery timeout is 12 seconds.
- The configured credential is server-side. It was not copied into source, browser variables, examples, logs or this report.
- The prompt mentioned `<EDI_1>\env.env`; that is not the verified configuration path. No environment file was changed during this phase.

## Example template

`backend/.env.example` was updated with placeholder-only settings:

```dotenv
GIS_OSM_HOSTED_BASE_URL=https://api.overpass.ch/v1
GIS_OSM_HOSTED_API_KEY=your_overpass_ch_api_key_here
GIS_OSM_DISCOVERY_TIMEOUT_SECONDS=12
GIS_OSM_PUBLIC_OVERPASS_FALLBACK_ENABLED=false
```

Configuration tests check the example values and fallback default. The actual key is not present in the example.

## Provider request contract

The implementation targets the documented keyed Overpass interpreter path and sends bounded Overpass QL. The provider docs describe POST with a form-encoded `data` field as supported. The service parsed returned OSM elements into GeoJSON line features; six successful live responses confirmed geometry, source IDs, attribution and provider data timestamp. The API key was not logged or returned to clients.

## Usage terms

The currently published Free Overpass tier is for evaluation/development and personal, educational or nonprofit projects; it excludes commercial use. The current plans page lists 10,000 requests/month, 30 requests/minute, one concurrent query, 60-second query time and 256 MiB for Free. Paid plans list commercial use. Check the account plan before production deployment because account entitlement was not inspected. [Pricing](https://overpass.ch/pricing) · [Terms](https://overpass.ch/legal/terms) · [Docs](https://overpass.ch/docs).

No key value, password, full environment dump or connection string is included in this report.
