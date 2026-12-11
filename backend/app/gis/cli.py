"""CLI for SRAMS National GIS checks, PBF acquisition, and resumable import."""

import argparse
import getpass
import json
import logging
import os
import sys

from sqlalchemy import inspect as sa_inspect, select
from sqlalchemy.exc import SQLAlchemyError

from ..config import Config
from ..database import Database
from ..models import Administrator, CivilEngineer, Department
from ..services.auth_service import AuthService
from ..services.directory_service import LocationDirectoryService
from ..services.registration_service import RegistrationService
from .corridor_backfill import backfill_road_corridors, inspect_corridor_backfill_plan
from .importer import (
    NationalOsmImporter,
    check_system_capacity,
    download_india_pbf,
    verify_pbf_md5,
)
from .maintenance_migration import (
    apply_006_migration,
    inspect_006_plan,
    rollback_006_migration,
)
from .metadata_backfill import (
    apply_metadata_backfill,
    inspect_metadata_backfill_plan,
    rollback_metadata_backfill,
)
from .migrate import apply_gis_mysql_migrations
from .mysql_tablespace import verify_mysql_external_tablespace
from .osm_ingestion.cli import handle_osm_ingestion_command, register_osm_ingestion_subparsers
from .roles_migration import (
    apply_005_migration,
    inspect_005_plan,
    rollback_005_migration,
)

logger = logging.getLogger("srams.gis.cli")


def _read_cli_password(password_env: str | None) -> str:
    if password_env:
        pw = os.environ.get(password_env, "")
        if not pw:
            raise ValueError(f"Environment variable {password_env} is unset or empty.")
        return pw
    pw = getpass.getpass("Enter password (never stored in command history): ")
    confirm = getpass.getpass("Confirm password: ")
    if pw != confirm:
        raise ValueError("Passwords did not match.")
    return pw


def main(argv=None) -> int:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    parser = argparse.ArgumentParser(prog="srams-gis", description="SRAMS National GIS CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check-system", help="Verify disk space, RAM, DB, and PBF availability.")

    dl = sub.add_parser("download-india", help="Download Geofabrik india-latest.osm.pbf safely.")
    dl.add_argument("--dest", default=None)
    dl.add_argument("--url", default=None)

    imp = sub.add_parser("import-india", help="Run or resume explicit full national OSM import.")
    imp.add_argument("--pbf", default=None)
    imp.add_argument("--work-dir", default=None)
    imp.add_argument("--db-url", default=None)
    imp.add_argument("--max-segment-length", type=float, default=None)
    imp.add_argument("--max-partitions", type=int, default=None)
    imp.add_argument("--partition", action="append", default=None)
    imp.add_argument("--estimate-capacity", action="store_true")
    imp.add_argument("--no-resume", action="store_true")
    imp.add_argument("--include-non-motorable", action="store_true")
    imp.add_argument(
        "--confirm-national",
        action="store_true",
        help="Required explicit confirmation before importing the entire 375-partition India network.",
    )

    reg_imp = sub.add_parser(
        "import-region",
        help="Selectively clip, segment, and activate a specific region/municipality (e.g. pune-pmc).",
    )
    reg_imp.add_argument(
        "--region",
        required=True,
        help="Target region slug, ID, or name to clip and import (e.g. pune-pmc).",
    )
    reg_imp.add_argument("--geojson", default=None, help="Optional verified boundary GeoJSON path.")
    reg_imp.add_argument("--pbf", default=None)
    reg_imp.add_argument("--work-dir", default=None)
    reg_imp.add_argument("--db-url", default=None)
    reg_imp.add_argument("--max-segment-length", type=float, default=None)
    reg_imp.add_argument("--skip-national-boundaries", action="store_true")
    reg_imp.add_argument("--no-archive-missing", action="store_true")
    reg_imp.add_argument("--include-non-motorable", action="store_true")

    st_cmd = sub.add_parser("status", help="Show current GIS coverage summary from database.")
    st_cmd.add_argument("--db-url", default=None)

    vmy = sub.add_parser(
        "verify-mysql-tablespace",
        help="Verify MySQL 8.0 external DATA DIRECTORY on D: and SRID 4326 spatial index.",
    )
    vmy.add_argument("--data-dir", default=None)
    vmy.add_argument("--db-url", default=None)
    vmy.add_argument(
        "--use-migrator",
        action="store_true",
        help="Require the temporary DB_MIGRATION_* account instead of falling back to DB_*.",
    )
    vmy.add_argument(
        "--phase",
        choices=("all", "prepare", "verify-recovery"),
        default="all",
        help="Run single-pass verification or two-phase restart recovery test.",
    )

    mig = sub.add_parser(
        "migrate-mysql",
        help="Apply GIS MySQL migrations 002 and 003 safely (using D: DATA DIRECTORY when configured).",
    )
    mig.add_argument("--data-dir", default=None)
    mig.add_argument("--db-url", default=None)
    mig.add_argument(
        "--use-migrator",
        action="store_true",
        help="Require the temporary DB_MIGRATION_* account instead of falling back to DB_*.",
    )

    enr = sub.add_parser(
        "enrich-road-metadata",
        help="Dry-run, apply, or rollback additive road_way_metadata search enrichment from cached OSM partitions.",
    )
    mode_grp = enr.add_mutually_exclusive_group()
    mode_grp.add_argument("--dry-run", action="store_true", help="Read-only preview (default).")
    mode_grp.add_argument("--apply", action="store_true", help="Create snapshot backup, apply migration 004, and backfill road_way_metadata.")
    mode_grp.add_argument("--rollback", action="store_true", help="Drop additive road_way_metadata table cleanly.")
    enr.add_argument("--partitions-dir", default=None, help="Directory containing cached partition JSONL files.")
    enr.add_argument("--partition", action="append", default=None, help="Specific partition JSONL file(s) to scan.")
    enr.add_argument("--backup-dir", default=None, help="Backup directory for pre-apply verification snapshots.")
    enr.add_argument("--confirm-drop", action="store_true", help="Required explicit safety confirmation when using --rollback.")
    enr.add_argument("--db-url", default=None)

    rmig = sub.add_parser(
        "migrate-roles",
        help="Dry-run, apply, or rollback additive migration 005 (revoked_auth_tokens, civil_engineers, road_maintenance_actions).",
    )
    rmig_grp = rmig.add_mutually_exclusive_group()
    rmig_grp.add_argument("--dry-run", action="store_true", help="Read-only preview (default).")
    rmig_grp.add_argument("--apply", action="store_true", help="Write backup snapshot and apply migration 005.")
    rmig_grp.add_argument("--rollback", action="store_true", help="Drop the 3 additive migration 005 tables cleanly.")
    rmig.add_argument("--backup-dir", default=None)
    rmig.add_argument("--confirm-drop", action="store_true")
    rmig.add_argument("--db-url", default=None)

    mmig = sub.add_parser(
        "migrate-maintenance",
        help="Dry-run, apply, or rollback additive migration 006 (assignment & inspection evidence columns).",
    )
    mmig_grp = mmig.add_mutually_exclusive_group()
    mmig_grp.add_argument("--dry-run", action="store_true")
    mmig_grp.add_argument("--apply", action="store_true")
    mmig_grp.add_argument("--rollback", action="store_true")
    mmig.add_argument("--backup-dir", default=None)
    mmig.add_argument("--confirm-drop", action="store_true")
    mmig.add_argument("--db-url", default=None)

    pdept = sub.add_parser(
        "provision-department",
        help="Secure operator CLI to bootstrap a verified municipality department & 4 initial administrators without hardcoded passwords.",
    )
    pdept.add_argument("--state-id", required=True)
    pdept.add_argument("--district-id", required=True)
    pdept.add_argument("--body-type", default="MUNICIPAL_CORPORATION")
    pdept.add_argument("--body-id", required=True)
    pdept.add_argument("--name", required=True)
    pdept.add_argument("--head", required=True)
    pdept.add_argument("--email", required=True)
    pdept.add_argument("--contact", required=True)
    pdept.add_argument("--password-env", default=None)
    pdept.add_argument("--db-url", default=None)

    peng = sub.add_parser(
        "provision-engineer",
        help="Secure operator CLI to provision a Municipal Civil Engineer under an existing department.",
    )
    peng.add_argument("--department-id", required=True)
    peng.add_argument("--full-name", required=True)
    peng.add_argument("--email", required=True)
    peng.add_argument("--designation", default="Municipal Civil Engineer")
    peng.add_argument("--password-env", default=None)
    peng.add_argument("--db-url", default=None)

    sstat = sub.add_parser(
        "set-account-status",
        help="Activate or deactivate a Department, Administrator, or Civil Engineer account.",
    )
    sstat.add_argument("--entity", required=True, choices=("department", "administrator", "engineer"))
    sstat.add_argument("--id", required=True, help="Department ID, Administration ID, or Engineer Code/ID.")
    sstat.add_argument("--status", required=True, choices=("ACTIVE", "DISABLED"))
    sstat.add_argument("--db-url", default=None)

    bcorr = sub.add_parser(
        "backfill-corridors",
        help="Dry-run or apply parent road_corridors backfill linking existing road_segments.",
    )
    bcorr_grp = bcorr.add_mutually_exclusive_group()
    bcorr_grp.add_argument("--dry-run", action="store_true", help="Read-only preview (default).")
    bcorr_grp.add_argument("--apply", action="store_true", help="Create missing corridors and link segments.")
    bcorr.add_argument("--batch-ways", type=int, default=500)
    bcorr.add_argument("--db-url", default=None)

    register_osm_ingestion_subparsers(sub)

    args = parser.parse_args(argv)
    cfg = Config.from_env()

    osm_rc = handle_osm_ingestion_command(args, cfg)
    if osm_rc is not None:
        return osm_rc

    if args.command == "check-system":
        cap = check_system_capacity(cfg.gis_data_dir)
        pbf_status = (
            verify_pbf_md5(cfg.gis_pbf_path)
            if __import__("os").path.isfile(cfg.gis_pbf_path)
            else {"exists": False, "path": cfg.gis_pbf_path}
        )
        print(
            json.dumps(
                {
                    "capacity": cap,
                    "db_configured": cfg.database_url is not None,
                    "migration_db_configured": cfg.migration_database_url is not None,
                    "pbf": pbf_status,
                },
                indent=2,
            )
        )
        return 0

    if args.command == "download-india":
        res = download_india_pbf(
            dest_path=args.dest or cfg.gis_pbf_path,
            url=args.url or cfg.gis_pbf_url,
        )
        print(json.dumps(res, indent=2))
        return 0

    ddl_commands = {"verify-mysql-tablespace", "migrate-mysql"}
    explicit_db_url = getattr(args, "db_url", None)
    use_migrator = bool(getattr(args, "use_migrator", False))
    if explicit_db_url:
        db_url = explicit_db_url
    elif args.command in ddl_commands:
        if use_migrator:
            db_url = cfg.migration_database_url
            if db_url is None:
                print(
                    json.dumps(
                        {
                            "error": (
                                "Migration account is not configured or is disabled "
                                "(check DB_MIGRATION_ENABLED and DB_MIGRATION_USER / DB_MIGRATION_PASSWORD)."
                            )
                        },
                        indent=2,
                    ),
                    file=sys.stderr,
                )
                return 2
        else:
            db_url = cfg.migration_database_url or cfg.database_url
    else:
        db_url = cfg.database_url

    if db_url is None:
        print(
            json.dumps(
                {
                    "error": (
                        "Database is not configured. Set DB_USER and DB_PASSWORD in process env "
                        "or configured external .env, or pass --db-url."
                    )
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 2

    db = Database(db_url)
    try:
        importer = NationalOsmImporter(
            database=db,
            work_dir=getattr(args, "work_dir", None) or cfg.gis_data_dir,
            directory_service=LocationDirectoryService(),
            max_segment_length_m=getattr(args, "max_segment_length", None)
            or cfg.gis_max_segment_length_m,
            include_non_motorable=bool(getattr(args, "include_non_motorable", False)),
        )
        if args.command == "status":
            tables = set(sa_inspect(db.engine).get_table_names())
            required_tables = {"admin_regions", "road_segments"}
            missing_tables = sorted(required_tables - tables)
            if missing_tables:
                print(
                    json.dumps(
                        {
                            "schema_ready": False,
                            "missing_tables": missing_tables,
                            "coverage": None,
                        },
                        indent=2,
                    )
                )
                return 0
            print(
                json.dumps(
                    {
                        "schema_ready": True,
                        "coverage": importer.coverage_report(),
                    },
                    indent=2,
                )
            )
            return 0

        if args.command == "verify-mysql-tablespace":
            target_dir = args.data_dir or cfg.gis_mysql_data_directory
            if not target_dir:
                print(
                    "Set GIS_MYSQL_DATA_DIRECTORY or pass --data-dir for this explicit verifier.",
                    file=sys.stderr,
                )
                return 2
            print(
                json.dumps(
                    verify_mysql_external_tablespace(db, target_dir, phase=args.phase), indent=2
                )
            )
            return 0

        if args.command == "migrate-mysql":
            target_dir = args.data_dir if args.data_dir is not None else cfg.gis_mysql_data_directory
            logger.warning(
                "Explicit schema mutation requested by 'migrate-mysql'; target URL is not logged."
            )
            print(json.dumps(apply_gis_mysql_migrations(db, data_directory=target_dir), indent=2))
            return 0

        if args.command == "enrich-road-metadata":
            parts_dir = args.partitions_dir or f"{cfg.gis_data_dir.rstrip('/\\\\')}/partitions"
            backup_dir = args.backup_dir or f"{cfg.gis_data_dir.rstrip('/\\\\')}/backups"
            if args.rollback:
                logger.warning("Explicit schema rollback requested by 'enrich-road-metadata --rollback'.")
                res = rollback_metadata_backfill(db, confirm_drop=bool(args.confirm_drop))
            elif args.apply:
                logger.warning("Explicit schema migration requested by 'enrich-road-metadata --apply'.")
                res = apply_metadata_backfill(
                    db,
                    partitions_dir=parts_dir,
                    partition_files=args.partition,
                    backup_dir=backup_dir,
                )
            else:
                res = inspect_metadata_backfill_plan(
                    db,
                    partitions_dir=parts_dir,
                    partition_files=args.partition,
                )
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0

        if args.command == "migrate-roles":
            backup_dir = args.backup_dir or f"{cfg.gis_data_dir.rstrip('/\\\\')}/backups"
            if args.rollback:
                logger.warning("Explicit schema rollback requested by 'migrate-roles --rollback'.")
                res = rollback_005_migration(db, confirm_drop=bool(args.confirm_drop))
            elif args.apply:
                logger.warning("Explicit schema migration requested by 'migrate-roles --apply'.")
                res = apply_005_migration(db, backup_dir=backup_dir)
            else:
                res = inspect_005_plan(db, backup_dir=backup_dir)
            print(json.dumps(res, indent=2))
            return 0

        if args.command == "migrate-maintenance":
            backup_dir = args.backup_dir or f"{cfg.gis_data_dir.rstrip('/\\\\')}/backups"
            if args.rollback:
                logger.warning("Explicit schema rollback requested by 'migrate-maintenance --rollback'.")
                res = rollback_006_migration(db, confirm_drop=bool(args.confirm_drop))
            elif args.apply:
                logger.warning("Explicit schema migration requested by 'migrate-maintenance --apply'.")
                res = apply_006_migration(db, backup_dir=backup_dir)
            else:
                res = inspect_006_plan(db, backup_dir=backup_dir)
            print(json.dumps(res, indent=2))
            return 0

        if args.command == "provision-department":
            pw = _read_cli_password(args.password_env)
            reg_svc = RegistrationService(
                db, LocationDirectoryService(), password_hash_method=cfg.password_hash_method
            )
            res = reg_svc.register(
                {
                    "state_id": args.state_id,
                    "district_id": args.district_id,
                    "governing_body_type": args.body_type,
                    "governing_body_id": args.body_id,
                    "department_name": args.name,
                    "department_head": args.head,
                    "official_email": args.email,
                    "contact_number": args.contact,
                    "password": pw,
                    "confirm_password": pw,
                }
            )
            print(json.dumps({"status": "provisioned", **res}, indent=2))
            return 0

        if args.command == "provision-engineer":
            pw = _read_cli_password(args.password_env)
            with db.session() as session:
                dept = session.execute(
                    select(Department).where(Department.department_id == args.department_id)
                ).scalar_one_or_none()
                if dept is None:
                    print(json.dumps({"error": "Department ID not found."}), file=sys.stderr)
                    return 2
            auth_svc = AuthService(
                db,
                secret_key=cfg.auth_secret_key,
                token_max_age_seconds=cfg.auth_token_max_age_seconds,
                password_hash_method=cfg.password_hash_method,
            )
            created = auth_svc.create_civil_engineer(
                {"role_type": "administration", "department_id": args.department_id},
                {
                    "full_name": args.full_name,
                    "email": args.email,
                    "designation": args.designation,
                    "password": pw,
                },
            )
            print(json.dumps({"status": "provisioned", "engineer": created}, indent=2))
            return 0

        if args.command == "set-account-status":
            with db.session() as session:
                with session.begin():
                    target_obj = None
                    if args.entity == "department":
                        target_obj = session.execute(
                            select(Department).where(Department.department_id == args.id)
                        ).scalar_one_or_none()
                    elif args.entity == "administrator":
                        target_obj = session.execute(
                            select(Administrator).where(Administrator.administration_id == args.id)
                        ).scalar_one_or_none()
                    elif args.entity == "engineer":
                        target_obj = session.execute(
                            select(CivilEngineer).where(
                                (CivilEngineer.engineer_code == args.id)
                                | (CivilEngineer.engineer_id == args.id)
                            )
                        ).scalar_one_or_none()
                    if target_obj is None:
                        print(json.dumps({"error": f"{args.entity} account not found."}), file=sys.stderr)
                        return 2
                    target_obj.status = args.status
                    session.flush()
            print(json.dumps({"entity": args.entity, "id": args.id, "status": args.status}, indent=2))
            return 0

        if args.command == "backfill-corridors":
            res = backfill_road_corridors(
                db,
                dry_run=not bool(args.apply),
                batch_ways=int(args.batch_ways or 500),
            )
            print(json.dumps(res, indent=2))
            return 0

        if args.command == "import-region":
            logger.warning(
                "Explicit GIS import requested; importer may create missing schema and write road data."
            )
            res = importer.import_region(
                region_identifier=args.region,
                pbf_path=args.pbf or cfg.gis_pbf_path,
                boundary_geojson_path=args.geojson,
                import_national_boundaries=not args.skip_national_boundaries,
                archive_missing_in_region=not args.no_archive_missing,
            )
            print(json.dumps(res, indent=2))
            return 0

        if args.command == "import-india":
            is_subset = bool(args.estimate_capacity or args.max_partitions or args.partition)
            if not is_subset and not args.confirm_national:
                print(
                    json.dumps(
                        {
                            "error": (
                                "Full national import (~51.9M segments) requires explicit --confirm-national. "
                                "Use `import-region --region pune-pmc` for the Pune-first deployment."
                            )
                        },
                        indent=2,
                    ),
                    file=sys.stderr,
                )
                return 2
            logger.warning(
                "Explicit GIS import requested; importer may create missing schema and write road data."
            )
            res = importer.run_import(
                pbf_path=args.pbf or cfg.gis_pbf_path,
                resume=not args.no_resume,
                max_partitions=args.max_partitions,
                estimate_capacity_only=args.estimate_capacity,
                partition_filter=args.partition,
            )
            print(json.dumps(res, indent=2))
            return 0
    except SQLAlchemyError as exc:
        orig_args = getattr(getattr(exc, "orig", None), "args", None) or ()
        mysql_errno = orig_args[0] if orig_args and isinstance(orig_args[0], int) else None
        print(
            json.dumps(
                {
                    "error": "Database command failed (details redacted to protect credentials).",
                    "error_type": type(exc).__name__,
                    "mysql_errno": mysql_errno,
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 2
    finally:
        if db.engine is not None:
            db.engine.dispose()

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
