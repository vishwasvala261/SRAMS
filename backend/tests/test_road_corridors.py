"""Tests for SRAMS Parent Road (`RoadCorridor`) + Multiple Road Segments (`RoadSegment`) architecture."""

import json
import os
import re
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.gis.importer import NationalOsmImporter
from app.gis.search_normalizer import build_way_metadata_fields
from app.gis.segmentation import SegmentedRoadRecord
from app.models.gis import (
    AdminRegion,
    CitizenReport,
    GisImportBatch,
    RoadAssessment,
    RoadCorridor,
    RoadSegment,
    RoadWayMetadata,
    generate_road_code,
)
from tests.conftest import FakeDirectory, make_payload
from tests.test_gis_pipeline import write_synthetic_pbf


def _seed_two_cities_and_roads(database):
    india_id = str(uuid.uuid4())
    mh_id, guj_id = str(uuid.uuid4()), str(uuid.uuid4())
    pune_dist, surat_dist = str(uuid.uuid4()), str(uuid.uuid4())
    pmc_id, smc_id = str(uuid.uuid4()), str(uuid.uuid4())
    pune_road_id, surat_road_id = str(uuid.uuid4()), str(uuid.uuid4())
    pune_seg1, pune_seg2, surat_seg1 = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())

    wkt_poly_mh = "POLYGON((72.6 15.6, 80.9 15.6, 80.9 22.1, 72.6 22.1, 72.6 15.6))"
    wkt_poly_guj = "POLYGON((68.1 20.1, 74.4 20.1, 74.4 24.7, 68.1 24.7, 68.1 20.1))"
    wkt_pune = "POLYGON((73.7 18.4, 74.0 18.4, 74.0 18.6, 73.7 18.6, 73.7 18.4))"
    wkt_surat = "POLYGON((72.7 21.1, 72.9 21.1, 72.9 21.3, 72.7 21.3, 72.7 21.1))"

    with database.session() as s:
        with s.begin():
            s.add_all(
                [
                    AdminRegion(
                        region_id=india_id,
                        name="India",
                        name_key="india",
                        region_type="country",
                        admin_level=2,
                        geometry=wkt_poly_mh,
                        min_lon=68.0,
                        min_lat=6.5,
                        max_lon=97.5,
                        max_lat=37.5,
                        verification_status="verified",
                        activation_status="active",
                    ),
                    AdminRegion(
                        region_id=mh_id,
                        name="Maharashtra",
                        name_key="maharashtra",
                        region_type="state",
                        admin_level=4,
                        parent_region_id=india_id,
                        lgd_code="27",
                        lgd_match_status="verified",
                        geometry=wkt_poly_mh,
                        min_lon=72.6,
                        min_lat=15.6,
                        max_lon=80.9,
                        max_lat=22.1,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=guj_id,
                        name="Gujarat",
                        name_key="gujarat",
                        region_type="state",
                        admin_level=4,
                        parent_region_id=india_id,
                        lgd_code="24",
                        lgd_match_status="verified",
                        geometry=wkt_poly_guj,
                        min_lon=68.1,
                        min_lat=20.1,
                        max_lon=74.4,
                        max_lat=24.7,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=pune_dist,
                        name="Pune",
                        name_key="pune",
                        region_type="district",
                        admin_level=5,
                        parent_region_id=mh_id,
                        lgd_code="490",
                        lgd_match_status="verified",
                        geometry=wkt_pune,
                        min_lon=73.4,
                        min_lat=18.0,
                        max_lon=74.9,
                        max_lat=19.2,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=surat_dist,
                        name="Surat",
                        name_key="surat",
                        region_type="district",
                        admin_level=5,
                        parent_region_id=guj_id,
                        lgd_code="459",
                        lgd_match_status="verified",
                        geometry=wkt_surat,
                        min_lon=72.6,
                        min_lat=21.0,
                        max_lon=73.1,
                        max_lat=21.4,
                        verification_status="verified",
                    ),
                    AdminRegion(
                        region_id=pmc_id,
                        name="Pune Municipal Corporation",
                        name_key="punemunicipalcorporation",
                        region_type="municipality",
                        admin_level=8,
                        parent_region_id=pune_dist,
                        geometry=wkt_pune,
                        min_lon=73.7,
                        min_lat=18.4,
                        max_lon=74.0,
                        max_lat=18.6,
                        verification_status="verified",
                        activation_status="active",
                    ),
                    AdminRegion(
                        region_id=smc_id,
                        name="Surat Municipal Corporation",
                        name_key="suratmunicipalcorporation",
                        region_type="municipality",
                        admin_level=8,
                        parent_region_id=surat_dist,
                        geometry=wkt_surat,
                        min_lon=72.7,
                        min_lat=21.1,
                        max_lon=72.9,
                        max_lat=21.3,
                        verification_status="verified",
                        activation_status="active",
                    ),
                ]
            )
            s.flush()
            s.add_all(
                [
                    RoadCorridor(
                        road_id=pune_road_id,
                        road_code="SRAMS-OSM-90101",
                        road_name="Bibwewadi Road",
                        road_name_mr="बिबवेवाडी रोड",
                        region_id=pmc_id,
                        country_region_id=india_id,
                        state_region_id=mh_id,
                        district_region_id=pune_dist,
                        municipality_region_id=pmc_id,
                        source_system="osm",
                        external_road_id="90101",
                        road_type="primary",
                        geometry="LINESTRING(73.85 18.48, 73.86 18.48)",
                        min_lon=73.85,
                        min_lat=18.48,
                        max_lon=73.86,
                        max_lat=18.48,
                        active=True,
                    ),
                    RoadCorridor(
                        road_id=surat_road_id,
                        road_code="SRAMS-OSM-90202",
                        road_name="Ghod Dod Road",
                        road_name_gu="ઘોડ દોડ રોડ",
                        region_id=smc_id,
                        country_region_id=india_id,
                        state_region_id=guj_id,
                        district_region_id=surat_dist,
                        municipality_region_id=smc_id,
                        source_system="osm",
                        external_road_id="90202",
                        road_type="secondary",
                        geometry="LINESTRING(72.80 21.17, 72.82 21.17)",
                        min_lon=72.80,
                        min_lat=21.17,
                        max_lon=72.82,
                        max_lat=21.17,
                        active=True,
                    ),
                ]
            )
            s.flush()
            s.add_all(
                [
                    RoadSegment(
                        segment_id=pune_seg1,
                        road_id=pune_road_id,
                        segment_key="bibwewadi-seg-1",
                        road_name="Bibwewadi Road",
                        osm_way_ids=json.dumps([90101]),
                        primary_osm_way_id=90101,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.850 18.480, 73.855 18.480)",
                        min_lon=73.850,
                        min_lat=18.480,
                        max_lon=73.855,
                        max_lat=18.480,
                        segment_length_m=95.0,
                        condition="yellow",
                        maintenance_priority="high",
                        country_region_id=india_id,
                        state_region_id=mh_id,
                        district_region_id=pune_dist,
                        municipality_region_id=pmc_id,
                        active=True,
                    ),
                    RoadSegment(
                        segment_id=pune_seg2,
                        road_id=pune_road_id,
                        segment_key="bibwewadi-seg-2",
                        road_name="Bibwewadi Road",
                        osm_way_ids=json.dumps([90101]),
                        primary_osm_way_id=90101,
                        highway="primary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.855 18.480, 73.860 18.480)",
                        min_lon=73.855,
                        min_lat=18.480,
                        max_lon=73.860,
                        max_lat=18.480,
                        segment_length_m=98.0,
                        condition="green",
                        maintenance_priority="low",
                        country_region_id=india_id,
                        state_region_id=mh_id,
                        district_region_id=pune_dist,
                        municipality_region_id=pmc_id,
                        active=True,
                    ),
                    RoadSegment(
                        segment_id=surat_seg1,
                        road_id=surat_road_id,
                        segment_key="ghod-dod-seg-1",
                        road_name="Ghod Dod Road",
                        osm_way_ids=json.dumps([90202]),
                        primary_osm_way_id=90202,
                        highway="secondary",
                        network_layer="motorable",
                        geometry="LINESTRING(72.80 21.17, 72.81 21.17)",
                        min_lon=72.80,
                        min_lat=21.17,
                        max_lon=72.81,
                        max_lat=21.17,
                        segment_length_m=100.0,
                        condition="red",
                        maintenance_priority="critical",
                        country_region_id=india_id,
                        state_region_id=guj_id,
                        district_region_id=surat_dist,
                        municipality_region_id=smc_id,
                        active=True,
                    ),
                ]
            )

    return {
        "pune_road_id": pune_road_id,
        "surat_road_id": surat_road_id,
        "pune_seg1": pune_seg1,
        "pune_seg2": pune_seg2,
        "surat_seg1": surat_seg1,
    }


def test_create_parent_road_assign_segments_and_reject_invalid_fk(database):
    """Covers Requirements 1, 2, and 3: creation, 1->Many relationship, and FK integrity."""
    generated_manual = generate_road_code(road_id=str(uuid.uuid4()))
    assert generated_manual.startswith("SRAMS-RD-")
    assert "PMC" not in generated_manual and "PUNE" not in generated_manual
    generated_osm = generate_road_code(source_system="osm", external_road_id="555123")
    assert generated_osm == "SRAMS-OSM-555123"

    road_id = str(uuid.uuid4())
    seg_a = str(uuid.uuid4())
    seg_b = str(uuid.uuid4())

    with database.session() as s:
        with s.begin():
            road = RoadCorridor(
                road_id=road_id,
                road_name="Station Road",
                source_system="manual",
                road_type="secondary",
                active=True,
            )
            s.add(road)
            s.flush()
            assert road.road_code.startswith("SRAMS-MANUAL-")

            s.add_all(
                [
                    RoadSegment(
                        segment_id=seg_a,
                        road_id=road_id,
                        segment_key="station-seg-1",
                        road_name="Station Road",
                        osm_way_ids="[0]",
                        primary_osm_way_id=0,
                        highway="secondary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.8 18.5, 73.801 18.5)",
                        min_lon=73.8,
                        min_lat=18.5,
                        max_lon=73.801,
                        max_lat=18.5,
                        segment_length_m=95.0,
                    ),
                    RoadSegment(
                        segment_id=seg_b,
                        road_id=road_id,
                        segment_key="station-seg-2",
                        road_name="Station Road",
                        osm_way_ids="[0]",
                        primary_osm_way_id=0,
                        highway="secondary",
                        network_layer="motorable",
                        geometry="LINESTRING(73.801 18.5, 73.802 18.5)",
                        min_lon=73.801,
                        min_lat=18.5,
                        max_lon=73.802,
                        max_lat=18.5,
                        segment_length_m=95.0,
                    ),
                ]
            )

    with database.session() as s:
        loaded_road = s.get(RoadCorridor, road_id)
        assert loaded_road is not None
        assert {seg.segment_id for seg in loaded_road.segments} == {seg_a, seg_b}
        loaded_seg = s.get(RoadSegment, seg_a)
        assert loaded_seg is not None and loaded_seg.road is not None
        assert loaded_seg.road.road_id == road_id

    # Requirement 3: segment referencing a nonexistent parent road must raise IntegrityError
    with pytest.raises(IntegrityError):
        with database.session() as s:
            with s.begin():
                s.add(
                    RoadSegment(
                        segment_id=str(uuid.uuid4()),
                        road_id=str(uuid.uuid4()),  # nonexistent road_corridors.road_id
                        segment_key="orphan-bad-fk",
                        road_name="Broken FK Road",
                        osm_way_ids="[999]",
                        primary_osm_way_id=999,
                        highway="residential",
                        network_layer="motorable",
                        geometry="LINESTRING(73.8 18.5, 73.801 18.5)",
                        min_lon=73.8,
                        min_lat=18.5,
                        max_lon=73.801,
                        max_lat=18.5,
                        segment_length_m=50.0,
                    )
                )


def test_osm_importer_same_way_grouping_and_repeat_idempotency(database, tmp_path):
    """Covers Requirements 4, 5, 6, and 7: UUID preservation, repeat import, no duplicate corridors."""
    pbf = str(tmp_path / "corridor_import.osm.pbf")
    work = str(tmp_path / "work")
    write_synthetic_pbf(pbf, include_removed_way=False)

    importer = NationalOsmImporter(
        database=database,
        work_dir=work,
        directory_service=FakeDirectory(source="live"),
        max_segment_length_m=100.0,
    )
    res1 = importer.run_import(pbf, batch_key="corr_run_1", resume=False)
    assert res1["status"] == "completed"

    with database.session() as s:
        corridor_2001 = s.scalars(
            select(RoadCorridor).where(
                RoadCorridor.source_system == "osm",
                RoadCorridor.external_road_id == "2001",
            )
        ).one()
        segs_2001 = s.scalars(
            select(RoadSegment).where(RoadSegment.primary_osm_way_id == 2001)
        ).all()
        assert len(segs_2001) >= 2
        assert all(seg.road_id == corridor_2001.road_id for seg in segs_2001)
        assert corridor_2001.road_code == "SRAMS-OSM-2001"
        assert corridor_2001.road_name == "FC Road"

        corridor_count_run1 = int(
            s.scalar(select(func.count()).select_from(RoadCorridor)) or 0
        )
        road_id_run1 = corridor_2001.road_id
        seg_uuids_run1 = {seg.segment_key: seg.segment_id for seg in segs_2001}

        # Attach historical report to confirm FK durability across repeat import
        first_seg_id = segs_2001[0].segment_id
        s.add(CitizenReport(segment_id=first_seg_id, latitude=18.52, longitude=73.84))
        s.add(
            RoadAssessment(
                segment_id=first_seg_id,
                condition="yellow",
                assessment_status="verified",
                evidence_count=1,
                unique_damage_count=1,
            )
        )
        s.commit()

    # Repeat import: must reuse existing RoadCorridor & RoadSegment UUIDs with zero duplicates
    res2 = importer.run_import(pbf, batch_key="corr_run_2", resume=False)
    assert res2["status"] == "completed"

    with database.session() as s:
        corridor_count_run2 = int(
            s.scalar(select(func.count()).select_from(RoadCorridor)) or 0
        )
        assert corridor_count_run2 == corridor_count_run1

        corridor_2001_after = s.scalars(
            select(RoadCorridor).where(
                RoadCorridor.source_system == "osm",
                RoadCorridor.external_road_id == "2001",
            )
        ).one()
        assert corridor_2001_after.road_id == road_id_run1
        assert corridor_2001_after.road_code == "SRAMS-OSM-2001"

        segs_2001_after = s.scalars(
            select(RoadSegment).where(RoadSegment.primary_osm_way_id == 2001)
        ).all()
        assert {seg.segment_key: seg.segment_id for seg in segs_2001_after} == seg_uuids_run1
        assert all(seg.geometry_version == 2 for seg in segs_2001_after)
        assert s.scalar(select(func.count()).select_from(CitizenReport)) == 1
        assert s.scalar(select(func.count()).select_from(RoadAssessment)) == 1


def test_prevents_merging_unrelated_same_name_roads_and_leaves_uncertain_unassigned(
    database, tmp_path
):
    """Covers Requirement 8 & Rule 7: two different OSM ways named 'MG Road' stay separate."""
    importer = NationalOsmImporter(
        database=database,
        work_dir=str(tmp_path / "work_merge"),
        directory_service=FakeDirectory(source="live"),
    )

    with database.session() as s:
        with s.begin():
            s.add(GisImportBatch(import_batch_id="b-merge-guard", source="test"))

    chunk = [
        SegmentedRoadRecord(
            segment_key="mg-north-1",
            primary_osm_way_id=50001,
            osm_way_ids_json=json.dumps([50001]),
            road_name="MG Road",
            road_ref=None,
            highway="primary",
            network_layer="motorable",
            surface="asphalt",
            smoothness=None,
            width_m=None,
            lanes=2,
            maxspeed=None,
            oneway=None,
            access=None,
            bridge=None,
            tunnel=None,
            layer=None,
            service_type=None,
            wkt_geometry="LINESTRING(73.84 18.51, 73.841 18.51)",
            min_lon=73.84,
            min_lat=18.51,
            max_lon=73.841,
            max_lat=18.51,
            segment_length_m=95.0,
            start_node_id=1,
            end_node_id=2,
            node_ids_json="[1, 2]",
            raw_tags_json=json.dumps({"name": "MG Road", "highway": "primary"}),
        ),
        SegmentedRoadRecord(
            segment_key="mg-south-1",
            primary_osm_way_id=50002,
            osm_way_ids_json=json.dumps([50002]),
            road_name="MG Road",
            road_ref=None,
            highway="primary",
            network_layer="motorable",
            surface="asphalt",
            smoothness=None,
            width_m=None,
            lanes=2,
            maxspeed=None,
            oneway=None,
            access=None,
            bridge=None,
            tunnel=None,
            layer=None,
            service_type=None,
            wkt_geometry="LINESTRING(77.59 12.97, 77.60 12.97)",
            min_lon=77.59,
            min_lat=12.97,
            max_lon=77.60,
            max_lat=12.97,
            segment_length_m=95.0,
            start_node_id=3,
            end_node_id=4,
            node_ids_json="[3, 4]",
            raw_tags_json=json.dumps({"name": "MG Road", "highway": "primary"}),
        ),
        SegmentedRoadRecord(
            segment_key="uncertain-way-0",
            primary_osm_way_id=0,
            osm_way_ids_json=json.dumps([0]),
            road_name="MG Road",
            road_ref=None,
            highway="residential",
            network_layer="motorable",
            surface=None,
            smoothness=None,
            width_m=None,
            lanes=None,
            maxspeed=None,
            oneway=None,
            access=None,
            bridge=None,
            tunnel=None,
            layer=None,
            service_type=None,
            wkt_geometry="LINESTRING(73.84 18.52, 73.841 18.52)",
            min_lon=73.84,
            min_lat=18.52,
            max_lon=73.841,
            max_lat=18.52,
            segment_length_m=80.0,
            start_node_id=None,
            end_node_id=None,
            node_ids_json="[]",
            raw_tags_json=json.dumps({"name": "MG Road", "highway": "residential"}),
        ),
    ]

    ins, upd = importer._flush_segment_chunk(chunk, batch_id="b-merge-guard", tree=None, meta=[])
    assert ins == 3 and upd == 0

    with database.session() as s:
        mg_corridors = s.scalars(
            select(RoadCorridor).where(RoadCorridor.road_name == "MG Road")
        ).all()
        assert len(mg_corridors) == 2
        assert {c.external_road_id for c in mg_corridors} == {"50001", "50002"}

        s1 = s.scalars(select(RoadSegment).where(RoadSegment.segment_key == "mg-north-1")).one()
        s2 = s.scalars(select(RoadSegment).where(RoadSegment.segment_key == "mg-south-1")).one()
        s_uncertain = s.scalars(
            select(RoadSegment).where(RoadSegment.segment_key == "uncertain-way-0")
        ).one()
        assert s1.road_id is not None and s2.road_id is not None
        assert s1.road_id != s2.road_id
        assert s_uncertain.road_id is None


def test_road_apis_and_strict_department_isolation(app, database):
    """Covers Requirements 9 and 10: /roads APIs, detail/segments, and cross-dept 403 isolation."""
    ids = _seed_two_cities_and_roads(database)
    c_anon = app.test_client()

    # 1. Unauthenticated requests must be rejected
    assert c_anon.get("/api/v1/roads").status_code == 401
    assert c_anon.get(f"/api/v1/roads/{ids['pune_road_id']}").status_code == 401
    assert c_anon.get(f"/api/v1/roads/{ids['pune_road_id']}/segments").status_code == 401

    # Register & login Pune Department Admin + Surat Department Admin
    c_pune = app.test_client()
    p_payload = make_payload()
    p_reg = c_pune.post("/api/departments/register", json=p_payload)
    assert p_reg.status_code == 201
    p_dept = p_reg.get_json()["department"]["department_id"]
    p_adm = p_reg.get_json()["administrators"][0]["administration_id"]
    p_login = c_pune.post(
        "/api/auth/login",
        json={"department_id": p_dept, "administration_id": p_adm, "password": p_payload["password"]},
    )
    assert p_login.status_code == 200
    p_csrf = p_login.get_json()["csrf_token"]

    # Provision a Pune Civil Engineer and login
    eng_res = c_pune.post(
        "/api/admin/engineers",
        json={
            "full_name": "Aarav Joshi",
            "date_of_birth": "1993-04-11",
            "mobile_number": "9876501234",
            "email": "aarav@pune.in",
            "qualification": "B.E. in Civil Engineering",
            "joining_date": "2026-11-27",
        },
        headers={"X-CSRF-Token": p_csrf},
    ).get_json()
    c_eng_pune = app.test_client()
    assert (
        c_eng_pune.post(
            "/api/engineer/auth/login",
            json={
                "department_id": p_dept,
                "engineer_id": eng_res["engineer"]["engineer_id"],
                "password": eng_res["credentials"]["temporary_password"],
            },
        ).status_code
        == 200
    )

    c_surat = app.test_client()
    s_payload = make_payload(
        department_name="Surat Road Maintenance Dept",
        state_id="24",
        district_id="459",
        governing_body_id="300459",
        official_email="roads@surat-test.example.in",
    )
    s_reg = c_surat.post("/api/departments/register", json=s_payload)
    assert s_reg.status_code == 201
    s_dept = s_reg.get_json()["department"]["department_id"]
    s_adm = s_reg.get_json()["administrators"][0]["administration_id"]
    assert (
        c_surat.post(
            "/api/auth/login",
            json={"department_id": s_dept, "administration_id": s_adm, "password": s_payload["password"]},
        ).status_code
        == 200
    )

    # 2. Pune Admin lists only Pune roads, never Surat roads
    pune_list = c_pune.get("/api/v1/roads")
    assert pune_list.status_code == 200
    pune_items = pune_list.get_json()["data"]["items"]
    assert [r["road_id"] for r in pune_items] == [ids["pune_road_id"]]
    assert pune_items[0]["summary"]["segment_count"] == 2
    assert pune_items[0]["summary"]["total_length_m"] == 193.0

    # Search by road_code and road_name
    by_code = c_pune.get("/api/v1/roads?q=SRAMS-OSM-90101")
    assert by_code.status_code == 200
    assert len(by_code.get_json()["data"]["items"]) == 1
    by_name = c_pune.get("/api/v1/roads?q=Bibwewadi")
    assert by_name.status_code == 200
    assert len(by_name.get_json()["data"]["items"]) == 1

    # 3. Road detail & segments APIs return correct segments
    detail_res = c_pune.get(f"/api/v1/roads/{ids['pune_road_id']}")
    assert detail_res.status_code == 200
    detail_data = detail_res.get_json()["data"]
    assert detail_data["road"]["road_code"] == "SRAMS-OSM-90101"
    assert detail_data["summary"]["segment_count"] == 2
    assert detail_data["summary"]["condition_summary"] == {"green": 1, "yellow": 1, "red": 0, "grey": 0}
    seg_features = detail_data["segments"]["features"]
    assert {f["properties"]["segment_id"] for f in seg_features} == {
        ids["pune_seg1"],
        ids["pune_seg2"],
    }
    assert all(f["properties"]["road_id"] == ids["pune_road_id"] for f in seg_features)

    segs_res = c_pune.get(f"/api/v1/roads/{ids['pune_road_id']}/segments")
    assert segs_res.status_code == 200
    assert segs_res.get_json()["data"]["total"] == 2

    # Existing segment detail exposes parent_road summary & road_id
    seg_detail_res = c_pune.get(f"/api/v1/road-segments/{ids['pune_seg1']}")
    assert seg_detail_res.status_code == 200
    seg_detail_data = seg_detail_res.get_json()["data"]
    assert seg_detail_data["parent_road"]["road_id"] == ids["pune_road_id"]
    assert seg_detail_data["segment"]["properties"]["road_code"] == "SRAMS-OSM-90101"

    # 4. Cross-department isolation: Pune admin/engineer cannot view Surat road, and vice versa
    assert c_pune.get(f"/api/v1/roads/{ids['surat_road_id']}").status_code == 403
    assert c_pune.get(f"/api/v1/roads/{ids['surat_road_id']}/segments").status_code == 403
    assert c_eng_pune.get(f"/api/v1/roads/{ids['surat_road_id']}").status_code == 403
    assert c_eng_pune.get(f"/api/v1/roads/{ids['pune_road_id']}").status_code == 200

    assert c_surat.get(f"/api/v1/roads/{ids['pune_road_id']}").status_code == 403
    surat_list = c_surat.get("/api/v1/roads").get_json()["data"]["items"]
    assert [r["road_id"] for r in surat_list] == [ids["surat_road_id"]]


def test_migration_015_is_safe_and_non_destructive():
    mig_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "migrations", "015_road_corridors.sql"
    )
    assert os.path.isfile(mig_path)
    with open(mig_path, "r", encoding="utf-8") as fh:
        content = fh.read()
    active_sql = "\n".join(
        line for line in content.splitlines() if not line.lstrip().startswith("--")
    )
    assert "CREATE TABLE IF NOT EXISTS road_corridors" in active_sql
    assert "COLLATE=utf8mb4_0900_ai_ci" in active_sql
    assert (
        "road_segments ADD COLUMN road_id VARCHAR(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL"
        in active_sql
    )
    assert "fk_road_segments_road_corridor" in active_sql
    assert not re.search(r"\b(DROP\s+TABLE|TRUNCATE|DELETE\s+FROM)\b", active_sql, re.IGNORECASE)


def test_comprehensive_parent_road_search_filtering_normalization_and_isolation(app, database):
    """Covers Part 10A (1-20): full/partial/code/Marathi/Gujarati/case/alias search, filters, cookie auth & isolation."""
    ids = _seed_two_cities_and_roads(database)

    # Seed additional parent roads in Pune: one zero-segment road, one with RoadWayMetadata alias/ref & null bbox
    pune_empty_road_id = str(uuid.uuid4())
    pune_fc_road_id = str(uuid.uuid4())
    pune_fc_seg_id = str(uuid.uuid4())

    with database.session() as s:
        with s.begin():
            pune_dist = s.scalars(select(AdminRegion).where(AdminRegion.name == "Pune")).one()
            pmc = s.scalars(
                select(AdminRegion).where(AdminRegion.name == "Pune Municipal Corporation")
            ).one()
            india = s.scalars(select(AdminRegion).where(AdminRegion.name == "India")).one()
            mh = s.scalars(select(AdminRegion).where(AdminRegion.name == "Maharashtra")).one()

            s.add_all(
                [
                    RoadCorridor(
                        road_id=pune_empty_road_id,
                        road_code="SRAMS-MANUAL-EMPTY01",
                        road_name="Paud Phata Link",
                        region_id=pmc.region_id,
                        country_region_id=india.region_id,
                        state_region_id=mh.region_id,
                        district_region_id=pune_dist.region_id,
                        municipality_region_id=pmc.region_id,
                        source_system="manual",
                        road_type="tertiary",
                        active=True,
                    ),
                    RoadCorridor(
                        road_id=pune_fc_road_id,
                        road_code="SRAMS-OSM-90303",
                        road_name="FC Road",
                        region_id=pmc.region_id,
                        country_region_id=india.region_id,
                        state_region_id=mh.region_id,
                        district_region_id=pune_dist.region_id,
                        municipality_region_id=pmc.region_id,
                        source_system="osm",
                        external_road_id="90303",
                        road_type="primary",
                        geometry=None,  # Deliberately omit corridor bbox/geometry to test child segment fallback bbox
                        active=True,
                    ),
                ]
            )
            s.flush()
            s.add(
                RoadSegment(
                    segment_id=pune_fc_seg_id,
                    road_id=pune_fc_road_id,
                    segment_key="fc-road-seg-1",
                    road_name="FC Road",
                    road_ref="NH48",
                    osm_way_ids=json.dumps([90303]),
                    primary_osm_way_id=90303,
                    highway="primary",
                    network_layer="motorable",
                    geometry="LINESTRING(73.841 18.520, 73.842 18.521)",
                    min_lon=73.841,
                    min_lat=18.520,
                    max_lon=73.842,
                    max_lat=18.521,
                    segment_length_m=92.0,
                    condition="green",
                    maintenance_priority="low",
                    country_region_id=india.region_id,
                    state_region_id=mh.region_id,
                    district_region_id=pune_dist.region_id,
                    municipality_region_id=pmc.region_id,
                    active=True,
                )
            )
            meta_fields = build_way_metadata_fields(
                {
                    "name": "FC Road",
                    "alt_name": "Fergusson College Road",
                    "name:gu": "એફસી રોડ",
                    "ref": "NH 48",
                    "highway": "primary",
                }
            )
            assert meta_fields is not None
            assert "એફસી રોડ" in meta_fields["search_text"]
            s.add(RoadWayMetadata(osm_way_id=90303, **meta_fields))

    # Register & login Pune Primary Admin + Surat Admin + unmapped Lucknow Admin
    c_pune = app.test_client()
    p_payload = make_payload()
    p_reg = c_pune.post("/api/departments/register", json=p_payload).get_json()
    c_pune.post(
        "/api/auth/login",
        json={
            "department_id": p_reg["department"]["department_id"],
            "administration_id": p_reg["administrators"][0]["administration_id"],
            "password": p_payload["password"],
        },
    )

    c_surat = app.test_client()
    s_payload = make_payload(
        department_name="Surat Roads Dept",
        state_id="24",
        district_id="459",
        governing_body_id="300459",
        official_email="roads2@surat-test.example.in",
    )
    s_reg = c_surat.post("/api/departments/register", json=s_payload).get_json()
    c_surat.post(
        "/api/auth/login",
        json={
            "department_id": s_reg["department"]["department_id"],
            "administration_id": s_reg["administrators"][0]["administration_id"],
            "password": s_payload["password"],
        },
    )

    c_lucknow = app.test_client()
    l_payload = make_payload(
        department_name="Lucknow Roads Dept",
        state_id="9",
        district_id="600",
        governing_body_id="300600",
        official_email="roads@lucknow-test.example.in",
    )
    l_reg = c_lucknow.post("/api/departments/register", json=l_payload).get_json()
    c_lucknow.post(
        "/api/auth/login",
        json={
            "department_id": l_reg["department"]["department_id"],
            "administration_id": l_reg["administrators"][0]["administration_id"],
            "password": l_payload["password"],
        },
    )

    # 1-3, 6-7: Full name, partial name, road code, case-insensitive, whitespace, empty query
    assert len(c_pune.get("/api/v1/roads?q=Bibwewadi%20Road").get_json()["data"]["items"]) == 1
    assert len(c_pune.get("/api/v1/roads?q=%20%20bibWe%20%20").get_json()["data"]["items"]) == 1
    assert len(c_pune.get("/api/v1/roads?q=SRAMS-OSM-90101").get_json()["data"]["items"]) == 1
    # Token-order-independent + RoadWayMetadata alias & normalized ref search
    assert len(c_pune.get("/api/v1/roads?q=Road%20Bibwewadi").get_json()["data"]["items"]) == 1
    assert (
        c_pune.get("/api/v1/roads?q=Fergusson%20College%20Road").get_json()["data"]["items"][0][
            "road_id"
        ]
        == pune_fc_road_id
    )
    assert (
        c_pune.get("/api/v1/roads?q=NH-48").get_json()["data"]["items"][0]["road_id"]
        == pune_fc_road_id
    )
    assert c_pune.get("/api/v1/roads?q=").get_json()["data"]["total"] == 3

    # 4-5: Marathi and Gujarati names
    assert (
        c_pune.get("/api/v1/roads?q=बिबवेवाडी").get_json()["data"]["items"][0]["road_id"]
        == ids["pune_road_id"]
    )
    assert (
        c_surat.get("/api/v1/roads?q=ઘોડ%20દોડ").get_json()["data"]["items"][0]["road_id"]
        == ids["surat_road_id"]
    )

    # 8-9: No-result and invalid/wildcard query handling
    no_res = c_pune.get("/api/v1/roads?q=DefinitelyNonexistentRoadXYZ").get_json()["data"]
    assert no_res["total"] == 0
    assert no_res["items"] == []
    assert no_res["search_status"] == "no_matches"

    wildcard_res = c_pune.get("/api/v1/roads?q=%25").get_json()["data"]
    assert wildcard_res["total"] == 0  # '%' is escaped, never acts as wildcard

    too_long = "x" * 201
    assert c_pune.get(f"/api/v1/roads?q={too_long}").status_code == 400

    # 10-11: road_type & bbox filtering
    prim = c_pune.get("/api/v1/roads?road_type=PRIMARY").get_json()["data"]
    assert prim["total"] == 2
    bbox_hit = c_pune.get("/api/v1/roads?bbox=73.845,18.475,73.865,18.485").get_json()["data"]
    assert [r["road_id"] for r in bbox_hit["items"]] == [ids["pune_road_id"]]
    assert c_pune.get("/api/v1/roads?bbox=invalid").status_code == 400

    # 12 & 20: Road detail fallback bbox from child segments + zero-segment parent road
    fc_detail = c_pune.get(f"/api/v1/roads/{pune_fc_road_id}").get_json()["data"]
    assert fc_detail["road"]["bbox"] == [73.841, 18.52, 73.842, 18.521]

    empty_detail = c_pune.get(f"/api/v1/roads/{pune_empty_road_id}")
    assert empty_detail.status_code == 200
    assert empty_detail.get_json()["data"]["summary"]["segment_count"] == 0
    assert empty_detail.get_json()["data"]["segments"]["features"] == []

    # 14 & 18: Individual segment detail isolation across cookie-authenticated departments
    assert c_pune.get(f"/api/v1/road-segments/{ids['pune_seg1']}").status_code == 200
    assert c_pune.get(f"/api/v1/road-segments/{ids['surat_seg1']}").status_code == 403
    assert c_pune.get(f"/api/v1/road-segments/{ids['surat_seg1']}/reports").status_code == 403
    assert c_surat.get(f"/api/v1/road-segments/{ids['pune_seg1']}").status_code == 403

    # Cookie-session parity on /road-segments bbox & /gis/summary & /road-segments/search
    seg_bbox = c_pune.get("/api/v1/road-segments?bbox=73.80,18.40,73.90,18.55").get_json()["data"]
    assert seg_bbox["meta"]["count"] == 3
    summary_res = c_pune.get("/api/v1/gis/summary").get_json()["data"]
    assert summary_res["total_segments"] == 3
    seg_search = c_pune.get("/api/v1/road-segments/search?q=Bibwewadi&group_by=segment").get_json()["data"]
    assert seg_search["total_groups"] == 2

    # 17: Unmapped Lucknow department sees zero roads and cannot read Pune or Surat roads
    lk_list = c_lucknow.get("/api/v1/roads").get_json()["data"]
    assert lk_list["items"] == []
    assert lk_list["search_status"] == "jurisdiction_unmapped_in_gis"
    assert c_lucknow.get(f"/api/v1/roads/{ids['pune_road_id']}").status_code == 403

    # 19: Nonexistent or invalid road UUID
    assert c_pune.get(f"/api/v1/roads/{uuid.uuid4()}").status_code == 404
    assert c_pune.get("/api/v1/roads/" + ("a" * 65)).status_code == 400

    # Authenticated zoom-16 MVT tile endpoint must return 200 (regression test for mvt_service or_ import)
    mvt_res = c_pune.get("/api/v1/gis/tiles/16/46209/29335.mvt?network_layer=motorable")
    assert mvt_res.status_code == 200
    assert mvt_res.mimetype == "application/vnd.mapbox-vector-tile"
