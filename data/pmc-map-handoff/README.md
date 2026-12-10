# SRAMS PMC Map Data Handoff Bundle

Compressed Pune Municipal Corporation (PMC) GIS dataset & OpenStreetMap boundary/partition extracts stored under GitHub's 100 MB per-file limit without requiring Git LFS.

## Contents

| File | Description |
| --- | --- |
| `pune_pmc_gis_staging.sqlite3.gz.part01`..`.part04` | Split gzipped SQLite dataset (`admin_regions`: 7,719; `road_segments`: 132,307; `road_segment_sources`: 132,307; `gis_import_batches`: 2; `gis_source_mappings`: 2) |
| `road_way_metadata.jsonl.gz` | Enriched road search & multilingual alias metadata (`5,670` OSM way records exported from `road_way_metadata`) |
| `india_latest__lat18_lon73.jsonl.gz`, `india_latest__lat18_lon74.jsonl.gz` | Extracted OpenStreetMap GeoJSONL road/node grid partitions covering Pune district & PMC (`18.0-19.0 N`, `73.0-75.0 E`) |
| `datameet_pmc_wards_2022.geojson` | Pune Municipal Corporation ward polygons (GeoJSON) |
| `SHA256SUMS.txt` | SHA-256 checksums for all archive files |

*(Full 1.64 GB `india-latest.osm.pbf` is omitted because it exceeds GitHub's 100 MB file cap and free LFS limits; download it directly from `https://download.geofabrik.de/asia/india/india-latest.osm.pbf` if needed.)*

## Restore Commands

**Python (cross-platform):**
```python
import glob, gzip, shutil
with open("pune_pmc_gis_staging.sqlite3.gz", "wb") as out:
    for part in sorted(glob.glob("pune_pmc_gis_staging.sqlite3.gz.part*")):
        out.write(open(part, "rb").read())
with gzip.open("pune_pmc_gis_staging.sqlite3.gz", "rb") as fi, open("pune_pmc_gis_staging.sqlite3", "wb") as fo:
    shutil.copyfileobj(fi, fo)
```

Verify file integrity using `SHA256SUMS.txt`.
