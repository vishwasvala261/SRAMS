"""
Tests for hosted OSM GeoParquet national ingestion (Gates B & C):
- Real PyArrow GeoParquet schema parsing
- Tag normalization, unfamiliar classification preservation, & lifecycle exclusion
- Geometry validation & invalid/out-of-bounds rejection
- Adjacent-cell deduplication & adaptive 504 subdivision
- Rate-limiting (429 Retry-After), 5xx retries, 403 quota pause, and checkpoint resume
- Isolated SQLite staging -> dry-run -> promotion -> idempotent re-run
- Strict Pune segment, UUID, assessment, citizen report, and maintenance preservation
"""

from datetime import datetime, timezone
import io
import json
import os
import tempfile

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from shapely.geometry import LineString, MultiLineString, Point, box
from sqlalchemy import func, select

from app.database import Database
from app.gis.osm_ingestion import (
    GridCell,
    HighwayPolicy,
    IngestionCheckpointStore,
    MissingCredentialsError,
    OhsomeProviderClient,
    OsmGridExtractor,
    QuotaExceededError,
    StagingPromoter,
    StagingStore,
    build_grid_for_bbox,
    build_india_grid,
    capture_baseline,
    decode_feature_geometry,
    national_coverage_report,
    normalize_osm_feature,
    parse_ohsome_parquet_bytes,
    verify_preservation,
)
from app.gis.osm_ingestion.cli import main as osm_cli_main
from app.gis.osm_ingestion.provider import SlidingWindowRateLimiter
from app.models.auth_roles import RoadMaintenanceAction
from app.models.gis import (
    AdminRegion,
    CitizenReport,
    GisSourceMapping,
    RoadAssessment,
    RoadSegment,
    RoadSegmentSource,
    RoadWayMetadata,
)


def _make_ohsome_parquet_bytes(rows: list) -> bytes:
    """Build an authentic ohsome API v2 `/extraction/features.parquet` payload via PyArrow."""
    schema = pa.schema(
        [
            ("osm_type", pa.string()),
            ("osm_id", pa.int64()),
            ("edit_timestamp", pa.timestamp("us", tz="UTC")),
            ("version", pa.int32()),
            ("minor_version", pa.int32()),
            ("tags", pa.map_(pa.string(), pa.string())),
            ("geom_type", pa.string()),
            ("geom", pa.binary()),
        ]
    )
    table = pa.Table.from_pylist(rows, schema=schema)
    buf = io.BytesIO()
    pq.write_table(table, buf)
    return buf.getvalue()


class _FakeHttpResponse:
    def __init__(self, status_code: int, content: bytes = b"", headers=None, text: str = ""):
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}
        self.text = text or (content.decode("utf-8", errors="ignore") if content else "")

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}")


class _MockOhsomeHttp:
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def get(self, url, timeout=15):
        self.calls.append(("GET", url, None))
        if url.endswith("/health"):
            return _FakeHttpResponse(200, text=json.dumps({"status": "Ok"}))
        if url.endswith("/metadata"):
            return _FakeHttpResponse(
                200,
                text=json.dumps(
                    {
                        "apiVersion": "2.1.3",
                        "temporalExtent": {"start": "2007-10-08T00:00:00Z", "end": "2026-12-09T21:17:54Z"},
                    }
                ),
            )
        return _FakeHttpResponse(404)

    def post(self, url, json=None, headers=None, timeout=240):
        self.calls.append(("POST", url, json))
        return self.handler(url, json, headers or {})


def test_parquet_parsing_normalization_lifecycle_and_geometry_validation():
    ts = datetime(2026, 12, 1, 10, 30, tzinfo=timezone.utc)
    nh48_line = LineString([(77.5900, 12.9700), (77.5940, 12.9700)])  # ~430m in Bengaluru
    busway_line = MultiLineString(
        [[(77.6000, 12.9750), (77.6010, 12.9750)], [(77.6010, 12.9750), (77.6020, 12.9750)]]
    )
    payload = _make_ohsome_parquet_bytes(
        [
            {
                "osm_type": "way",
                "osm_id": 9001001,
                "edit_timestamp": ts,
                "version": 4,
                "minor_version": 1,
                "tags": [("highway", "trunk"), ("name", "Hosur Road"), ("ref", "NH 48"), ("lanes", "6")],
                "geom_type": "LineString",
                "geom": nh48_line.wkb,
            },
            {
                "osm_type": "way",
                "osm_id": 9001002,
                "edit_timestamp": ts,
                "version": 1,
                "minor_version": 0,
                "tags": [("highway", "proposed"), ("name", "Future Link")],
                "geom_type": "LineString",
                "geom": nh48_line.wkb,
            },
            {
                "osm_type": "way",
                "osm_id": 9001003,
                "edit_timestamp": ts,
                "version": 2,
                "minor_version": 0,
                "tags": [("highway", "busway"), ("name", "BMTC Transit Lane")],
                "geom_type": "MultiLineString",
                "geom": busway_line.wkb,
            },
            {
                "osm_type": "way",
                "osm_id": 9001004,
                "edit_timestamp": ts,
                "version": 1,
                "minor_version": 0,
                "tags": [("highway", "residential"), ("disused", "yes")],
                "geom_type": "LineString",
                "geom": nh48_line.wkb,
            },
            {
                "osm_type": "way",
                "osm_id": 9001005,
                "edit_timestamp": ts,
                "version": 1,
                "minor_version": 0,
                "tags": [("highway", "residential")],
                "geom_type": "Point",
                "geom": Point(77.59, 12.97).wkb,  # Non-linear must be rejected
            },
        ]
    )

    feats = parse_ohsome_parquet_bytes(payload)
    assert len(feats) == 5

    policy = HighwayPolicy(include_non_motorable=True, include_unfamiliar_highways=True)

    # 1. Valid NH48 trunk
    w1, r1 = normalize_osm_feature(
        osm_type=feats[0].osm_type,
        osm_id=feats[0].osm_id,
        raw_tags=feats[0].tags,
        edit_timestamp=feats[0].edit_timestamp,
        policy=policy,
    )
    assert r1 is None and w1 is not None
    assert w1.highway == "trunk" and w1.network_layer == "motorable"
    assert w1.lanes == 6 and w1.road_ref == "NH 48"
    g1, gerr1 = decode_feature_geometry(feats[0].geom_wkb)
    assert gerr1 is None and g1 is not None

    # 2. Lifecycle status 'proposed' rejected explicitly
    w2, r2 = normalize_osm_feature(osm_type="way", osm_id=9001002, raw_tags=feats[1].tags, policy=policy)
    assert w2 is None and r2 == "lifecycle_highway:proposed"

    # 3. Unfamiliar classification 'busway' preserved under network_layer='other'
    w3, r3 = normalize_osm_feature(osm_type="way", osm_id=9001003, raw_tags=feats[2].tags, policy=policy)
    assert w3 is not None and r3 is None
    assert w3.highway == "busway" and w3.network_layer == "other"
    assert json.loads(w3.raw_tags_json)["highway"] == "busway"

    # 4. Lifecycle flag 'disused=yes' rejected
    w4, r4 = normalize_osm_feature(osm_type="way", osm_id=9001004, raw_tags=feats[3].tags, policy=policy)
    assert w4 is None and r4 == "lifecycle_flag:disused"

    # 5. Non-linear geometry & out-of-bounds WGS84 rejected
    g5, gerr5 = decode_feature_geometry(feats[4].geom_wkb)
    assert g5 is None and gerr5 == "unsupported_geometry_type:Point"
    g_oob, gerr_oob = decode_feature_geometry(LineString([(210.0, 12.0), (210.1, 12.1)]).wkb)
    assert g_oob is None and gerr_oob == "coordinates_out_of_wgs84_bounds"


def test_provider_retries_429_504_403_and_missing_credentials():
    # Missing API key fails fast before making requests
    no_key_client = OhsomeProviderClient(api_key="", session=_MockOhsomeHttp(lambda *a: None))
    cell = build_grid_for_bbox((77.5, 12.9, 77.7, 13.1), step_deg=0.2)[0]
    with pytest.raises(MissingCredentialsError):
        no_key_client.extract_cell_parquet(cell, filter_expr="highway=*", snapshot_time="latest")

    # Sliding window limiter triggers sleep when quota per window is reached
    t_clock = [100.0]
    slept = []
    limiter = SlidingWindowRateLimiter(
        max_requests=2,
        window_seconds=60.0,
        sleep_fn=lambda d: (slept.append(d), t_clock.__setitem__(0, t_clock[0] + d)),
        monotonic_fn=lambda: t_clock[0],
    )
    assert limiter.acquire() == 0.0
    assert limiter.acquire() == 0.0
    w = limiter.acquire()
    assert w > 59.0 and len(slept) == 1

    # 429 Retry-After then 503 then 200 recovery
    attempts = {"n": 0}
    sample_pq = _make_ohsome_parquet_bytes(
        [
            {
                "osm_type": "way",
                "osm_id": 777,
                "edit_timestamp": datetime(2026, 12, 1, tzinfo=timezone.utc),
                "version": 1,
                "minor_version": 0,
                "tags": [("highway", "primary"), ("name", "MG Road")],
                "geom_type": "LineString",
                "geom": LineString([(77.59, 12.97), (77.60, 12.97)]).wkb,
            }
        ]
    )

    def _retry_handler(url, payload, headers):
        attempts["n"] += 1
        assert payload["clip"] is False
        assert headers.get("authorization") == "test-key"
        if attempts["n"] == 1:
            return _FakeHttpResponse(429, headers={"Retry-After": "1"})
        if attempts["n"] == 2:
            return _FakeHttpResponse(503)
        return _FakeHttpResponse(200, content=sample_pq, headers={"x-ratelimit-remaining": "99"})

    client_sleeps = []
    client = OhsomeProviderClient(
        api_key="test-key",
        max_retries=4,
        requests_per_minute=15,
        session=_MockOhsomeHttp(_retry_handler),
        sleep_fn=lambda s: client_sleeps.append(s),
    )
    feats = client.extract_cell_features(cell, filter_expr="highway=*", snapshot_time="2026-12-09T21:17:54Z")
    assert len(feats) == 1 and feats[0].osm_id == 777
    assert attempts["n"] == 3 and len(client_sleeps) == 2
    assert client.last_rate_limit.remaining == 99

    # 403 Quota Exceeded raises QuotaExceededError cleanly with reset epoch
    quota_client = OhsomeProviderClient(
        api_key="test-key",
        session=_MockOhsomeHttp(
            lambda *a: _FakeHttpResponse(403, headers={"x-ratelimit-reset": "1799999999"})
        ),
    )
    with pytest.raises(QuotaExceededError) as exc_info:
        quota_client.extract_cell_parquet(cell, filter_expr="highway=*", snapshot_time="latest")
    assert exc_info.value.reset_epoch == 1799999999


def test_grid_extraction_subdivision_dedup_quota_resume_and_isolated_pune_preservation():
    with tempfile.TemporaryDirectory() as tmpdir:
        target_url = f"sqlite:///{os.path.join(tmpdir, 'isolated_target.sqlite3')}"
        staging_url = f"sqlite:///{os.path.join(tmpdir, 'isolated_staging.sqlite3')}"
        target_db = Database(target_url)
        try:
            target_db.create_all()

            # Seed India -> Maharashtra (Pune PMC active + existing assessed road) & Karnataka (inactive, empty)
            pune_way_existing = 250171873
            blr_way_new = 880012345
            mh_way_new = 880054321

            with target_db.session() as s:
                with s.begin():
                    s.add_all(
                        [
                            AdminRegion(
                                region_id="reg-in",
                                name="India",
                                name_key="india",
                                region_type="country",
                                admin_level=2,
                                geometry=box(72.0, 12.0, 78.5, 20.0).wkt,
                                min_lon=72.0,
                                min_lat=12.0,
                                max_lon=78.5,
                                max_lat=20.0,
                                verification_status="verified",
                                activation_status="inactive",
                            ),
                            AdminRegion(
                                region_id="reg-mh",
                                name="Maharashtra",
                                name_key="maharashtra",
                                region_type="state",
                                admin_level=4,
                                parent_region_id="reg-in",
                                lgd_code="27",
                                geometry=box(72.6, 17.5, 75.5, 19.5).wkt,
                                min_lon=72.6,
                                min_lat=17.5,
                                max_lon=75.5,
                                max_lat=19.5,
                                verification_status="verified",
                                activation_status="inactive",
                            ),
                            AdminRegion(
                                region_id="reg-ka",
                                name="Karnataka",
                                name_key="karnataka",
                                region_type="state",
                                admin_level=4,
                                parent_region_id="reg-in",
                                lgd_code="29",
                                geometry=box(77.0, 12.5, 78.2, 13.5).wkt,
                                min_lon=77.0,
                                min_lat=12.5,
                                max_lon=78.2,
                                max_lat=13.5,
                                verification_status="verified",
                                activation_status="inactive",
                            ),
                            AdminRegion(
                                region_id="reg-pmc",
                                name="Pune Municipal Corporation",
                                name_key="punemunicipalcorporation",
                                region_type="municipality",
                                admin_level=8,
                                parent_region_id="reg-mh",
                                geometry=box(73.75, 18.45, 73.95, 18.60).wkt,
                                min_lon=73.75,
                                min_lat=18.45,
                                max_lon=73.95,
                                max_lat=18.60,
                                verification_status="verified",
                                activation_status="active",
                            ),
                        ]
                    )
                    s.flush()
                    # Pre-existing Pune road segment with active RED assessment + citizen report + maintenance
                    s.add(
                        RoadSegment(
                            segment_id="pune-seg-1",
                            segment_key="pune-legacy-node-key",
                            road_name="Pune Existing Road",
                            osm_way_ids=json.dumps([pune_way_existing]),
                            primary_osm_way_id=pune_way_existing,
                            highway="primary",
                            network_layer="motorable",
                            geometry=LineString([(73.840, 18.520), (73.841, 18.520)]).wkt,
                            min_lon=73.840,
                            min_lat=18.520,
                            max_lon=73.841,
                            max_lat=18.520,
                            segment_length_m=105.0,
                            country_region_id="reg-in",
                            state_region_id="reg-mh",
                            municipality_region_id="reg-pmc",
                            condition="red",
                            assessment_status="verified",
                            maintenance_priority="critical",
                            report_count=1,
                            active=True,
                        )
                    )
                    s.flush()
                    s.add(
                        RoadSegmentSource(
                            segment_id="pune-seg-1",
                            source_type="osm_way",
                            osm_way_id=pune_way_existing,
                        )
                    )
                    s.add(
                        RoadAssessment(
                            assessment_id="assess-1",
                            segment_id="pune-seg-1",
                            condition="red",
                            assessment_status="verified",
                            maintenance_priority="critical",
                        )
                    )
                    s.add(
                        CitizenReport(
                            report_id="rep-1",
                            segment_id="pune-seg-1",
                            latitude=18.520,
                            longitude=73.8405,
                            privacy_status="redacted",
                        )
                    )
                    s.add(
                        RoadMaintenanceAction(
                            action_id="maint-1",
                            segment_id="pune-seg-1",
                            actor_role="civil_engineer",
                            actor_id="ENG-0001",
                            department_id="MHPN000001",
                            new_condition="red",
                            new_priority="critical",
                            work_status="scheduled",
                        )
                    )
        finally:
            if target_db.engine is not None:
                target_db.engine.dispose()

        ts_utc = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
        pune_overlap_pq = _make_ohsome_parquet_bytes(
            [
                {
                    "osm_type": "way",
                    "osm_id": pune_way_existing,  # Same OSM way ID already in Pune DB
                    "edit_timestamp": ts_utc,
                    "version": 5,
                    "minor_version": 0,
                    "tags": [("highway", "primary"), ("name", "Pune Existing Road"), ("ref", "SH60")],
                    "geom_type": "LineString",
                    "geom": LineString([(73.840, 18.520), (73.841, 18.520)]).wkb,
                },
                {
                    "osm_type": "way",
                    "osm_id": mh_way_new,
                    "edit_timestamp": ts_utc,
                    "version": 1,
                    "minor_version": 0,
                    "tags": [("highway", "secondary"), ("name", "Baramati Bypass"), ("ref", "SH 114")],
                    "geom_type": "LineString",
                    "geom": LineString([(74.50, 18.15), (74.505, 18.15)]).wkb,
                },
            ]
        )
        blr_pq = _make_ohsome_parquet_bytes(
            [
                {
                    "osm_type": "way",
                    "osm_id": blr_way_new,
                    "edit_timestamp": ts_utc,
                    "version": 3,
                    "minor_version": 0,
                    "tags": [("highway", "trunk"), ("name", "MG Road"), ("alt_name", "Mahatma Gandhi Road"), ("ref", "NH44")],
                    "geom_type": "LineString",
                    "geom": LineString([(77.590, 12.970), (77.594, 12.970)]).wkb,
                },
                {
                    "osm_type": "way",
                    "osm_id": mh_way_new,  # Deliberate cross-cell duplicate also seen earlier
                    "edit_timestamp": ts_utc,
                    "version": 1,
                    "minor_version": 0,
                    "tags": [("highway", "secondary"), ("name", "Baramati Bypass")],
                    "geom_type": "LineString",
                    "geom": LineString([(74.50, 18.15), (74.505, 18.15)]).wkb,
                },
            ]
        )
        empty_pq = _make_ohsome_parquet_bytes([])

        # Cells:
        # 1) Pune/MH dense cell -> 1st call 504 -> splits into 4 subcells -> subcells return data + empty
        # 2) BLR cell -> 1st attempt hits 403 QuotaExceededError -> checkpoint pauses cleanly -> resumed run gets blr_pq
        cells = [
            GridCell(cell_id="mh_pune_cell", min_lon=73.5, min_lat=18.0, max_lon=74.6, max_lat=19.0),
            GridCell(cell_id="ka_blr_cell", min_lon=77.4, min_lat=12.8, max_lon=78.0, max_lat=13.4),
        ]

        quota_tripped = {"done": False}
        subdivided_once = {"done": False}

        def _cell_handler(url, payload, headers):
            xmin, ymin, xmax, ymax = payload["aoi"]
            span = xmax - xmin
            if abs(xmin - 73.5) < 0.01 and span > 1.0 and not subdivided_once["done"]:
                subdivided_once["done"] = True
                return _FakeHttpResponse(504)
            if xmin < 76.0:
                # SW/SE subcells cover Pune & Baramati; NW/NE empty
                return _FakeHttpResponse(200, content=pune_overlap_pq if ymin < 18.5 else empty_pq)
            if not quota_tripped["done"]:
                quota_tripped["done"] = True
                return _FakeHttpResponse(403, headers={"x-ratelimit-reset": "1800000000"})
            return _FakeHttpResponse(200, content=blr_pq)

        client = OhsomeProviderClient(api_key="test-key", requests_per_minute=60, session=_MockOhsomeHttp(_cell_handler), sleep_fn=lambda _: None)
        staging = StagingStore(staging_url)
        ckpts = IngestionCheckpointStore(tmpdir)
        try:
            extractor = OsmGridExtractor(provider=client, staging=staging, checkpoints=ckpts, min_cell_deg=0.25)

            # Run 1 stops cleanly on 403 QuotaExceeded without losing completed subcells
            s1 = extractor.run_extraction(batch_key="gate_c_test", cells=cells, snapshot_time="2026-12-09T12:00:00Z")
            assert s1["status"] == "quota_paused"
            assert s1["by_status"]["subdivided"] == 1
            assert s1["quota_pause_info"]["reset_epoch"] == 1800000000

            # Run 2 resumes cleanly from checkpoint and extracts BLR cell
            s2 = extractor.run_extraction(batch_key="gate_c_test", cells=cells, resume=True)
            assert s2["status"] == "completed"
            assert s2["by_status"]["empty"] == 2
            assert s2["by_status"]["completed"] == 3  # 2 non-empty MH subcells + 1 KA cell

            # Capture Pune baseline before promotion & run dry-run
            before = capture_baseline(target_db, data_dir=tmpdir)
            assert before["pune_active_segments"] == 1
            assert before["distinct_osm_ways"] == 1

            promoter = StagingPromoter(staging=staging, target_db=target_db, max_segment_length_m=100.0)
            dry = promoter.dry_run_summary("gate_c_test")
            assert dry["preserved_existing_ways_skipped"] == 1  # Pune way 250171873 protected!
            assert dry["expected_new_ways"] == 2  # mh_way_new + blr_way_new (cross-cell dup excluded!)
            assert dry["expected_new_segments"] >= 6

            # Promote into isolated DB
            prom1 = promoter.promote("gate_c_test", snapshot_timestamp="2026-12-09T12:00:00Z")
            assert prom1["inserted_ways"] == 2
            assert prom1["preserved_existing_ways_skipped"] == 1
            assert prom1["inserted_segments"] == dry["expected_new_segments"]

            # Repeated promote run is 100% idempotent
            prom2 = promoter.promote("gate_c_test", snapshot_timestamp="2026-12-09T12:00:00Z")
            assert prom2["inserted_ways"] == 0 and prom2["inserted_segments"] == 0

            # Verify Pune preservation + unassessed new roads + Karnataka coverage audit
            after = capture_baseline(target_db, data_dir=tmpdir)
            pres = verify_preservation(before, after)
            assert pres["all_passed"] is True

            with target_db.session() as ts:
                # Pune segment unchanged (exact UUID, condition='red', zero duplicate way 250171873 rows)
                pune_rows = ts.execute(
                    select(RoadSegment).where(RoadSegment.primary_osm_way_id == pune_way_existing)
                ).scalars().all()
                assert len(pune_rows) == 1
                assert pune_rows[0].segment_id == "pune-seg-1"
                assert pune_rows[0].condition == "red"
                assert pune_rows[0].assessment_status == "verified"

                # Bengaluru MG Road imported as unassessed grey/unverified under Karnataka (still inactive jurisdiction)
                blr_rows = ts.execute(
                    select(RoadSegment).where(RoadSegment.primary_osm_way_id == blr_way_new)
                ).scalars().all()
                assert len(blr_rows) >= 4  # ~430m split into <=100m segments
                assert all(r.condition == "grey" and r.assessment_status == "unverified" for r in blr_rows)
                assert all(r.state_region_id == "reg-ka" for r in blr_rows)

                # Metadata & provenance preserved
                meta_blr = ts.get(RoadWayMetadata, blr_way_new)
                assert meta_blr is not None and "NH44" in (meta_blr.normalized_refs or "")
                assert ts.scalar(select(func.count()).select_from(GisSourceMapping)) == 2

            cov = national_coverage_report(target_db)
            assert cov["states_with_roads"] == 2  # Maharashtra + Karnataka
            assert cov["unassigned_state_segments"] == 0
        finally:
            staging.close()
            if target_db.engine is not None:
                target_db.engine.dispose()


def test_india_grid_helper_and_cli_grid_command(capsys):
    india_bbox_grid = build_india_grid(None, step_deg=5.0)
    assert len(india_bbox_grid) >= 30

    rc = osm_cli_main(["osm-grid", "--step-deg", "5.0", "--db-url", "sqlite:///:memory:"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["total_cells"] == len(india_bbox_grid)
    assert out["using_admin_regions_mask"] is False
