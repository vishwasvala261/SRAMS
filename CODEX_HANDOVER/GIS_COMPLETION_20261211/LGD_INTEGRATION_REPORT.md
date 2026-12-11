# LGD Integration Report — 2026-12-11

## Existing implementation

`backend/app/services/directory_service.py` already had the India LGD keyless adapter for states, districts and blocks, a cache, Maharashtra district/local-body adapters, and credential-gated NAPIX. Existing routes exposed states, districts, body types and local bodies. NAPIX remains disabled unless its base URL, consumer key and secret are all configured; no NAPIX call or endpoint assumption was made.

## Changes

- Added `OpenLgdDirectoryProvider.fetch_subdistricts()` using the documented `GET /v1/subdistricts` endpoint and either `district` or `state` query filters (both can be supplied and are kept as a parent-consistency constraint).
- Normalizes LGD `code`/`name`, retains `district_code`, `district_name` and `state_code` when supplied, and drops rows with missing/mismatched parent codes instead of fabricating relationships.
- Added `/api/locations/subdistricts?district_id=...` and `/api/locations/subdistricts?state_id=...`; district can be combined with state. At least one parent selector is required.
- Added Maharashtra `POST /GetTalukasOfDistrict` with form field `distcode`, matching the official web-service document; normalized its actual `subdistrictcode` and `subdistrictnameenglish` fields.
- Subdistrict responses carry provider/source URL, reported data source/license, `source_date`, `ingested_at`, local retrieval timestamp, cache state, and explicit `stale=true` if a previously fetched value is used after expiry and upstream failure.
- No code maps blocks into talukas. Blocks remain a separate hierarchy level.

## Live read-only verification

The current documented India LGD Index endpoints returned HTTP 200:

| Endpoint/query | Result | Freshness reported by upstream |
|---|---:|---|
| `/v1/states` | 36 rows | source date `07Dec2026`; ingestion `2026-12-07T12:34:37.592Z` |
| `/v1/districts?state=27` | 36 rows; Pune resolved as code `490` | same source metadata |
| `/v1/subdistricts?district=490` | 14 rows | same source metadata |
| `/v1/blocks?district=490` | 14 rows | same source metadata |

The Maharashtra official HTTP POST `GetAllDistricts` returned HTTP 200 with 36 rows. `GetTalukasOfDistrict` for district code `490` returned HTTP 200 with 14 rows. Direct comparison against India LGD's Pune subdistrict response found all 14 code/name pairs matched, with the same codes `4187`–`4200` and all Maharashtra records reporting district code `490`. `GetLocalBodiesOfDistrict` for Pune returned HTTP 200 with 1,406 rows and fields `districtcode`, `subdistrictcode`, `villagecode`, local body English/local names, and local body type, matching the existing adapter's expected response properties. A GET probe of the documented IP endpoint over HTTPS failed with `SSLError`; the official document specifies only HTTP. These were read-only directory lookups; no credentials or personal information were sent. The official Maharashtra PDF is dated 2022-10-10 and documents POST and the `distcode` input.

## Rate limits and source quality

Current docs for the independent India LGD mirror state a limit of 100 requests per 15 minutes per IP and return source date, ingestion timestamp and attribution. SRAMS applies its TTL cache and retains this metadata for subdistrict results. The request library has bounded retries, including HTTP 429 handling. The TTL cache is per process; it does not deduplicate simultaneous misses across workers, so production deployment should use a shared cache or a provider-wide single-flight/rate gate before scaling. The API is an independent mirror of LGD-related Ministry data, not itself a government API. It is therefore attributed as mirror data, not misrepresented as an official endpoint.

Official docs: [API documentation](https://india-lgd-index-api.vercel.app/docs), [API README](https://github.com/shrinivas-sn/india-lgd-index-api/blob/main/README.md), and [Maharashtra LGD Web Services PDF](https://mahavillages.mahabhumi.gov.in/pdf/LGD%20WebServices.pdf).

## Limits / follow-up

Older states, districts and blocks response objects still expose only coarse source/cache metadata; uniform source freshness metadata for every existing administrative response is not yet implemented. Maharashtra local-body integration existed before this task and was not rewritten; only the official taluka contract was added and the documented district/taluka calls were live checked. HTTPS availability for the Maharashtra IP endpoint is not documented or verified. NAPIX remains unconfigured and its organization-specific request contract still needs official docs/credentials.
