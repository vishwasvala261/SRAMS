# PMC Dataset Discovery Report — 2026-12-11

## Result

The reported approximately 1.6 GB PMC road dataset was **not found** in the scoped search. No file was opened, extracted, moved or modified. No database was accessed.

## Search performed

Read-only recursive filesystem metadata scan of:

- `D:\Downloads`
- `<EDI_1>` (excluding dependency/build/cache directories such as `node_modules`, virtual environments, `.gradle`, `build`, `dist`, `.git`, and `__pycache__`)
- `<configured-external-tablespace>` (metadata only; no `.ibd` contents opened)

Name patterns included Pune, PMC, road, network, GIS, spatial, India and OSM. Extensions included GeoPackage, Shapefile, GeoJSON/JSON, PBF/OSM, MBTiles, SQLite/DB, SQL, ZIP/7z/RAR and file geodatabase. Files of at least 50 MB were listed.

Relevant-looking results were only `D:\Downloads\floorplan3d-complete.zip` (89,920,549 bytes; name/content not established as road data) and existing MySQL tablespace files under `<configured-external-tablespace>\srams_db` (metadata only, excluded from inspection). The claimed 1.6 GB dataset did not appear. The project contains `backend/app/gis/data/pune_pmc_boundary.geojson` and pilot southern Pune candidate files, which are not the reported inventory.

## Import preparation

No dataset means schema, CRS, row count, IDs, attributes, geometry validity, licensing and checksums cannot be assessed. No import manifest or importer was prepared; inventing one without the source schema would be misleading. No production import occurred.

## User input required

Please provide the exact full path of the original PMC dataset or its archive (or place it in `D:\Downloads` and provide its exact filename). Do not send credentials. Once located, inspect archive contents and metadata before extraction; do not overwrite existing data.
