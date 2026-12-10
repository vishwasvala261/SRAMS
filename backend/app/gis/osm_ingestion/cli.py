"""Operator CLI for hosted OSM GeoParquet ingestion (`python -m app.gis.osm_ingestion.cli ...`)."""

import argparse
import importlib
import json
import os
import sys
from typing import List, Optional, Sequence

from ...config import Config
from ...database import Database
from .audit import capture_baseline, national_coverage_report, verify_preservation
from .checkpoints import IngestionCheckpointStore
from .extractor import OsmGridExtractor
from .grid import GridCell, build_grid_for_bbox, build_india_grid
from .normalizer import HighwayPolicy
from .promoter import StagingPromoter
from .provider import DEFAULT_OHSOME_V2_URL, OhsomeProviderClient, ProviderError
from .staging import StagingStore


def register_osm_ingestion_subparsers(sub) -> None:
    """Attach hosted OSM GeoParquet ingestion commands to an existing `argparse` subparser."""
    pinfo = sub.add_parser(
        "osm-provider-info",
        help="Check ohsome API v2 health/metadata, PyArrow availability, and credential presence.",
    )
    pinfo.add_argument("--ohsome-url", default=None)

    pgrid = sub.add_parser(
        "osm-grid",
        help="Generate and inspect deterministic India land grid cells without writing to MySQL.",
    )
    pgrid.add_argument("--step-deg", type=float, default=0.5)
    pgrid.add_argument("--db-url", default=None)
    pgrid.add_argument("--limit-preview", type=int, default=10)

    pext = sub.add_parser(
        "osm-extract",
        help="Extract GeoParquet highway ways from ohsome API v2 into isolated staging.",
    )
    pext.add_argument("--batch-key", default="india_ohsome_v2")
    pext.add_argument("--staging-url", default=None, help="SQLite/SQLAlchemy URL for isolated staging DB.")
    pext.add_argument("--work-dir", default=None)
    pext.add_argument("--db-url", default=None, help="Target DB (read-only) for admin grid intersection.")
    pext.add_argument("--step-deg", type=float, default=0.5)
    pext.add_argument("--aoi", default=None, help="Optional small test bbox 'min_lon,min_lat,max_lon,max_lat'.")
    pext.add_argument("--time", default="latest", help="ISO-8601 UTC snapshot timestamp or 'latest'.")
    pext.add_argument("--max-cells", type=int, default=None)
    pext.add_argument("--req-per-min", type=int, default=12)
    pext.add_argument("--motorable-only", action="store_true")
    pext.add_argument("--no-resume", action="store_true")
    pext.add_argument("--ohsome-url", default=None)

    pval = sub.add_parser("osm-validate", help="Summarize validation, highway classes, and cell states in staging.")
    pval.add_argument("--batch-key", default="india_ohsome_v2")
    pval.add_argument("--staging-url", default=None)
    pval.add_argument("--work-dir", default=None)

    pdry = sub.add_parser(
        "osm-promote-dry-run",
        help="Read-only comparison of staged OSM ways against target DB & Pune preservation baseline.",
    )
    pdry.add_argument("--batch-key", default="india_ohsome_v2")
    pdry.add_argument("--staging-url", default=None)
    pdry.add_argument("--work-dir", default=None)
    pdry.add_argument("--db-url", default=None)
    pdry.add_argument("--update-existing-metadata", action="store_true")

    pprom = sub.add_parser(
        "osm-promote",
        help="Promote validated staged ways into target GIS DB with bounded transactions & Pune preservation.",
    )
    pprom.add_argument("--batch-key", default="india_ohsome_v2")
    pprom.add_argument("--staging-url", default=None)
    pprom.add_argument("--work-dir", default=None)
    pprom.add_argument("--db-url", default=None)
    pprom.add_argument("--chunk-size", type=int, default=500)
    pprom.add_argument("--update-existing-metadata", action="store_true")
    pprom.add_argument(
        "--confirm-promote",
        action="store_true",
        help="Explicit operator confirmation required before writing staged ways into target DB.",
    )

    pst = sub.add_parser("osm-status", help="Inspect resumable checkpoint progress for a batch.")
    pst.add_argument("--batch-key", default="india_ohsome_v2")
    pst.add_argument("--work-dir", default=None)

    ppause = sub.add_parser("osm-pause", help="Request graceful pause at next cell boundary.")
    ppause.add_argument("--batch-key", default="india_ohsome_v2")
    ppause.add_argument("--work-dir", default=None)

    paud = sub.add_parser("osm-audit", help="Run read-only Pune preservation baseline & State/UT coverage audit.")
    paud.add_argument("--db-url", default=None)
    paud.add_argument("--work-dir", default=None)


def _default_staging_url(work_dir: str, explicit_url: Optional[str]) -> str:
    if explicit_url:
        return explicit_url
    os.makedirs(work_dir, exist_ok=True)
    db_file = os.path.join(os.path.abspath(work_dir), "osm_ingestion_staging.sqlite3").replace("\\", "/")
    return f"sqlite:///{db_file}"


def handle_osm_ingestion_command(args, cfg: Config) -> Optional[int]:
    cmd = getattr(args, "command", None)
    if cmd not in {
        "osm-provider-info",
        "osm-grid",
        "osm-extract",
        "osm-validate",
        "osm-promote-dry-run",
        "osm-promote",
        "osm-status",
        "osm-pause",
        "osm-audit",
    }:
        return None

    work_dir = os.path.abspath(getattr(args, "work_dir", None) or cfg.gis_data_dir)
    os.makedirs(work_dir, exist_ok=True)

    if cmd == "osm-provider-info":
        pyarrow_ok = True
        pyarrow_ver = None
        try:
            pa = importlib.import_module("pyarrow")
            pyarrow_ver = getattr(pa, "__version__", "unknown")
        except Exception as exc:
            pyarrow_ok = False
            pyarrow_ver = f"{type(exc).__name__}: {exc}"

        client = OhsomeProviderClient(base_url=args.ohsome_url)
        live_probe = {}
        try:
            live_probe = client.fetch_health_and_metadata()
        except Exception as exc:
            live_probe = {"error": f"{type(exc).__name__}: {exc}"}

        print(
            json.dumps(
                {
                    "provider": "ohsome_v2",
                    "base_url": client.base_url or DEFAULT_OHSOME_V2_URL,
                    "api_key_configured": bool(client.api_key),
                    "pyarrow_available": pyarrow_ok,
                    "pyarrow_version": pyarrow_ver,
                    "rate_limit_policy": "15 requests / 60s (client default 12/min); 240s extraction timeout",
                    "live_health_and_metadata": live_probe,
                },
                indent=2,
            )
        )
        return 0

    if cmd == "osm-status":
        ckpts = IngestionCheckpointStore(work_dir)
        print(json.dumps(ckpts.summarize(ckpts.load(args.batch_key)), indent=2))
        return 0

    if cmd == "osm-pause":
        ckpts = IngestionCheckpointStore(work_dir)
        flag = ckpts.request_pause(args.batch_key)
        print(json.dumps({"batch_key": args.batch_key, "pause_requested": True, "flag_path": flag}, indent=2))
        return 0

    if cmd == "osm-validate":
        staging = StagingStore(_default_staging_url(work_dir, args.staging_url))
        try:
            print(json.dumps(staging.validation_summary(args.batch_key), indent=2))
            return 0
        finally:
            staging.close()

    db_url = getattr(args, "db_url", None) or cfg.database_url
    db = Database(db_url) if db_url else None

    try:
        if cmd == "osm-grid":
            cells = build_india_grid(db, step_deg=float(args.step_deg))
            used_mask = any(c.state_hint for c in cells)
            print(
                json.dumps(
                    {
                        "step_deg": float(args.step_deg),
                        "total_cells": len(cells),
                        "using_admin_regions_mask": used_mask,
                        "sample_cells": [c.to_dict() for c in cells[: max(0, int(args.limit_preview))]],
                    },
                    indent=2,
                )
            )
            return 0

        if cmd == "osm-audit":
            if db is None or not db.is_configured:
                print(json.dumps({"error": "Database URL required for osm-audit."}), file=sys.stderr)
                return 2
            baseline = capture_baseline(db, data_dir=work_dir)
            cov = national_coverage_report(db)
            print(json.dumps({"baseline": baseline, "coverage": cov}, indent=2))
            return 0

        if cmd == "osm-extract":
            if args.aoi:
                parts = [float(x.strip()) for x in str(args.aoi).split(",")]
                if len(parts) != 4:
                    raise ValueError("--aoi must be 'min_lon,min_lat,max_lon,max_lat'")
                cells: List[GridCell] = build_grid_for_bbox(
                    (parts[0], parts[1], parts[2], parts[3]),
                    step_deg=float(args.step_deg),
                )
            else:
                cells = build_india_grid(db, step_deg=float(args.step_deg))

            policy = HighwayPolicy(include_non_motorable=not bool(args.motorable_only))
            client = OhsomeProviderClient(
                base_url=args.ohsome_url,
                requests_per_minute=int(args.req_per_min),
            )
            staging = StagingStore(_default_staging_url(work_dir, args.staging_url))
            ckpts = IngestionCheckpointStore(work_dir)
            try:
                extractor = OsmGridExtractor(
                    provider=client,
                    staging=staging,
                    checkpoints=ckpts,
                    policy=policy,
                )
                summary = extractor.run_extraction(
                    batch_key=args.batch_key,
                    cells=cells,
                    snapshot_time=args.time,
                    max_cells=args.max_cells,
                    resume=not bool(args.no_resume),
                )
                print(json.dumps(summary, indent=2))
                return 0
            except ProviderError as exc:
                print(json.dumps({"error": str(exc), "error_type": type(exc).__name__}, indent=2), file=sys.stderr)
                return 2
            finally:
                staging.close()

        if cmd in {"osm-promote-dry-run", "osm-promote"}:
            if db is None or not db.is_configured:
                print(json.dumps({"error": "Database URL required for promotion."}), file=sys.stderr)
                return 2
            staging = StagingStore(_default_staging_url(work_dir, args.staging_url))
            try:
                promoter = StagingPromoter(
                    staging=staging,
                    target_db=db,
                    max_segment_length_m=cfg.gis_max_segment_length_m,
                    chunk_size=int(getattr(args, "chunk_size", 500) or 500),
                    preserve_existing_ways=True,
                    update_existing_metadata=bool(args.update_existing_metadata),
                )
                if cmd == "osm-promote-dry-run":
                    before = capture_baseline(db, data_dir=work_dir)
                    dry = promoter.dry_run_summary(args.batch_key)
                    print(json.dumps({"pune_baseline": before, "dry_run": dry}, indent=2))
                    return 0

                if not args.confirm_promote:
                    print(
                        json.dumps(
                            {
                                "error": "Promotion writes to the target DB; pass --confirm-promote after reviewing osm-promote-dry-run."
                            },
                            indent=2,
                        ),
                        file=sys.stderr,
                    )
                    return 2

                before = capture_baseline(db, data_dir=work_dir)
                ckpts = IngestionCheckpointStore(work_dir)
                ckpt = ckpts.load(args.batch_key) or {}
                res = promoter.promote(
                    args.batch_key,
                    snapshot_timestamp=str(ckpt.get("snapshot_timestamp") or ""),
                )
                after = capture_baseline(db, data_dir=work_dir)
                pres = verify_preservation(before, after)
                print(
                    json.dumps(
                        {"promotion": res, "preservation": pres, "after_baseline": after},
                        indent=2,
                    )
                )
                return 0 if pres["all_passed"] else 2
            finally:
                staging.close()
    finally:
        if db is not None and db.engine is not None:
            db.engine.dispose()

    return 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="srams-osm-ingest",
        description="SRAMS Hosted OSM GeoParquet Ingestion CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    register_osm_ingestion_subparsers(sub)
    args = parser.parse_args(argv)
    cfg = Config.from_env()
    code = handle_osm_ingestion_command(args, cfg)
    return 1 if code is None else code


if __name__ == "__main__":
    raise SystemExit(main())
