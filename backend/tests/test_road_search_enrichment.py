"""Tests for OSM road metadata enrichment, search normalization, dry-run/apply/rollback, and corridor search."""

import json
import uuid

from sqlalchemy import func, select

from app.gis.metadata_backfill import (
    apply_metadata_backfill,
    inspect_metadata_backfill_plan,
    rollback_metadata_backfill,
)
from app.gis.search_normalizer import (
    build_way_metadata_fields,
    expand_ref_tokens,
    normalize_text,
    parse_query_intent,
)
from app.models.gis import AdminRegion, RoadSegment, RoadSegmentSource, RoadWayMetadata


def test_ref_and_text_normalization_rules():
    assert expand_ref_tokens("NH48", "NH4", "AH47")[:6] == [
        "NH48",
        "NH 48",
        "NH-48",
        "NH4",
        "NH 4",
        "NH-4",
    ]
    assert "NH65" in expand_ref_tokens("NH60;65")
    assert "NH 65" in expand_ref_tokens("NH60;65")
    assert normalize_text("Old Pune\u2013Mumbai Highway") == "old pune mumbai highway"
    assert normalize_text("F.C. Road") == "fc road"

    q_nh48 = parse_query_intent("NH 48")
    assert q_nh48["is_ref_query"] is True
    assert "nh48" in q_nh48["ref_variants"]

    q_fc = parse_query_intent("FC Road")
    assert "ferguson college road" in q_fc["name_variants"]
    assert "fergusson college road" in q_fc["name_variants"]

    # Suffix fallback on MG Road never adds bare 'mg' substring that false-matches unrelated words
    q_mg = parse_query_intent("MG Road")
    assert "mg" not in q_mg["name_variants"]
    assert "mahatma gandhi road" in q_mg["name_variants"]

    assert build_way_metadata_fields({"highway": "residential"}) is None
    fields = build_way_metadata_fields(
        {
            "highway": "primary",
            "name": "Gopal Krushna Gokhale Path",
            "alt_name": "FC Road",
            "name:mr": "गोपाळ कृष्ण गोखले पथ",
            "ref": "SH60",
        }
    )
    assert fields is not None
    assert "SH 60" in fields["normalized_refs"]
    assert "fc road" in fields["search_text"].lower()
    assert "गोपाळ कृष्ण गोखले पथ" in fields["search_text"]


def _seed_enrichment_fixture(database, tmp_path):
    """Create minimal Pune hierarchy, existing segments lacking aliases, and matching partition JSONL."""
    state_id = str(uuid.uuid4())
    dist_id = str(uuid.uuid4())
    muni_id = str(uuid.uuid4())
    poly_wkt = "POLYGON((73.80 18.45, 73.92 18.45, 73.92 18.58, 73.80 18.58, 73.80 18.45))"

    ways_spec = [
        # Two segments of NH48 (no space in road_ref) -> far enough to show corridor grouping
        (
            22840770,
            "Katraj - Dehu Road Bypass",
            "NH48",
            "trunk",
            [(73.812, 18.471, 73.813, 18.472), (73.813, 18.472, 73.814, 18.473)],
            {
                "highway": "trunk",
                "name": "Katraj - Dehu Road Bypass",
                "name:mr": "कात्रज - देहू रोड बाह्यवळण महामार्ग",
                "ref": "NH48",
                "ref:old": "NH4",
                "int_ref": "AH47",
            },
        ),
        # FC Road (stored in OSM alt_name; DB road_name only had Gopal Krushna Gokhale Path)
        (
            229849144,
            "Gopal Krushna Gokhale Path",
            "SH60",
            "primary",
            [(73.841, 18.520, 73.8415, 18.521), (73.8415, 18.521, 73.842, 18.522)],
            {
                "highway": "primary",
                "name": "Gopal Krushna Gokhale Path",
                "name:mr": "गोपाळ कृष्ण गोखले पथ",
                "alt_name": "Ferguson College Road",
                "alt_name:mr": "फर्ग्युसन कॉलेज रस्ता",
                "ref": "SH60",
            },
        ),
        # JM Road (stored in alt_name='JM Road')
        (
            207872394,
            "Jangli Maharaj Path",
            "SH60",
            "primary",
            [(73.847, 18.521, 73.848, 18.522)],
            {
                "highway": "primary",
                "name": "Jangli Maharaj Path",
                "name:mr": "जंगली महाराज पथ",
                "alt_name": "JM Road",
                "ref": "SH60",
            },
        ),
        # MG Road (Mahatma Gandhi Marg, alt_name='MG Road')
        (
            52768476,
            "Mahatma Gandhi Marg",
            None,
            "primary",
            [(73.878, 18.507, 73.879, 18.508)],
            {
                "highway": "primary",
                "name": "Mahatma Gandhi Marg",
                "name:mr": "महात्मा गांधी मार्ग",
                "alt_name": "MG Road",
            },
        ),
        # Karve Road across two disconnected portions (> 2 km apart)
        (
            1043506204,
            "Karve Road",
            "SH60",
            "primary",
            [(73.832, 18.508, 73.833, 18.509), (73.802, 18.488, 73.803, 18.489)],
            {
                "highway": "primary",
                "name": "Karve Road",
                "name:mr": "कर्वे रस्ता",
                "ref": "SH60",
            },
        ),
    ]

    seg_ids = []
    with database.session() as s:
        with s.begin():
            s.add_all(
                [
                    AdminRegion(
                        region_id=state_id,
                        name="Maharashtra",
                        name_key="maharashtra",
                        region_type="state",
                        admin_level=4,
                        geometry=poly_wkt,
                        min_lon=72.6,
                        min_lat=15.6,
                        max_lon=80.9,
                        max_lat=22.1,
                        verification_status="verified",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=dist_id,
                        name="Pune District",
                        name_key="pune",
                        region_type="district",
                        admin_level=5,
                        parent_region_id=state_id,
                        geometry=poly_wkt,
                        min_lon=73.4,
                        min_lat=18.0,
                        max_lon=74.9,
                        max_lat=19.2,
                        verification_status="verified",
                        activation_status="inactive",
                    ),
                    AdminRegion(
                        region_id=muni_id,
                        name="Pune Municipal Corporation",
                        name_key="punemunicipalcorporation",
                        region_type="municipality",
                        admin_level=8,
                        parent_region_id=dist_id,
                        geometry=poly_wkt,
                        min_lon=73.73,
                        min_lat=18.38,
                        max_lon=74.02,
                        max_lat=18.62,
                        verification_status="verified",
                        activation_status="active",
                    ),
                ]
            )
            for wid, rname, rref, hw, coords_list, _tags in ways_spec:
                for idx, (x1, y1, x2, y2) in enumerate(coords_list):
                    sid = str(uuid.uuid4())
                    seg_ids.append(sid)
                    s.add(
                        RoadSegment(
                            segment_id=sid,
                            segment_key=f"way-{wid}-{idx}",
                            road_name=rname,
                            road_ref=rref,
                            osm_way_ids=json.dumps([wid]),
                            primary_osm_way_id=wid,
                            highway=hw,
                            network_layer="motorable",
                            geometry=f"LINESTRING({x1} {y1}, {x2} {y2})",
                            min_lon=min(x1, x2),
                            min_lat=min(y1, y2),
                            max_lon=max(x1, x2),
                            max_lat=max(y1, y2),
                            segment_length_m=110.0,
                            state_region_id=state_id,
                            district_region_id=dist_id,
                            municipality_region_id=muni_id,
                            active=True,
                        )
                    )
                    s.add(
                        RoadSegmentSource(
                            segment_id=sid,
                            osm_way_id=wid,
                            raw_tags_json=json.dumps({"highway": hw, "name": rname, "ref": rref}),
                        )
                    )

    part_dir = tmp_path / "partitions"
    part_dir.mkdir(parents=True, exist_ok=True)
    part_file = part_dir / "india_latest__lat18_lon73.jsonl"
    with open(part_file, "w", encoding="utf-8") as fh:
        for wid, _rname, _rref, _hw, coords_list, tags in ways_spec:
            x1, y1, x2, y2 = coords_list[0]
            fh.write(
                json.dumps(
                    {"id": wid, "n": [1, 2], "c": [[x1, y1], [x2, y2]], "t": tags},
                    ensure_ascii=False,
                )
                + "\n"
            )

    return {
        "state_id": state_id,
        "district_id": dist_id,
        "muni_id": muni_id,
        "segment_ids": sorted(seg_ids),
        "partitions_dir": str(part_dir),
        "backup_dir": str(tmp_path / "backups"),
    }


def test_metadata_backfill_dry_run_apply_preserve_uuids_and_rollback(database, tmp_path):
    fix = _seed_enrichment_fixture(database, tmp_path)

    # 1. Dry-run preserves database completely untouched (0 segments modified)
    dry = inspect_metadata_backfill_plan(database, partitions_dir=fix["partitions_dir"])
    assert dry["mode"] == "dry_run"
    assert dry["affected_counts"]["existing_road_segments_modified"] == 0
    assert dry["affected_counts"]["road_way_metadata_rows_to_upsert"] == 5
    assert dry["affected_counts"]["segments_receiving_search_metadata"] == 8
    assert dry["sample_search_preview"]["NH 48"]["matching_ways"] == 1
    assert dry["sample_search_preview"]["FC Road"]["matching_ways"] == 1
    assert dry["sample_search_preview"]["JM Road"]["matching_ways"] == 1
    assert dry["sample_search_preview"]["MG Road"]["matching_ways"] == 1

    # 2. Apply creates backup, verifies snapshot & counts, populates road_way_metadata, and preserves all segment UUIDs
    applied = apply_metadata_backfill(
        database,
        partitions_dir=fix["partitions_dir"],
        backup_dir=fix["backup_dir"],
    )
    assert applied["mode"] == "applied"
    assert applied["backup_verified"] is True
    assert applied["counts_verified"] is True
    assert applied["verified_counts"]["road_way_metadata"] == 5
    assert applied["verified_counts"]["segments_receiving_search_metadata"] == 8
    assert applied["inserted"] == 5
    assert applied["existing_records_preserved"] is True

    # Idempotent re-run updates existing 5 rows without inserting duplicates
    reapplied = apply_metadata_backfill(
        database,
        partitions_dir=fix["partitions_dir"],
        backup_dir=fix["backup_dir"],
    )
    assert reapplied["inserted"] == 0
    assert reapplied["updated"] == 5

    with database.session() as s:
        current_seg_ids = sorted(s.execute(select(RoadSegment.segment_id)).scalars().all())
        assert current_seg_ids == fix["segment_ids"]
        assert s.scalar(select(func.count()).select_from(RoadWayMetadata)) == 5

    # 3. Rollback requires explicit confirm_drop=True and leaves road_segments untouched
    import pytest

    with pytest.raises(ValueError):
        rollback_metadata_backfill(database)

    rb = rollback_metadata_backfill(database, confirm_drop=True)
    assert rb["road_way_metadata_exists"] is False
    assert rb["preserved_counts"]["road_segments"] == 8
    assert rb["preserved_counts"]["road_segment_sources"] == 8


def test_normalized_corridor_search_and_location_ranking_api(client, database, tmp_path):
    fix = _seed_enrichment_fixture(database, tmp_path)
    apply_metadata_backfill(
        database,
        partitions_dir=fix["partitions_dir"],
        backup_dir=fix["backup_dir"],
    )

    # NH 48 (with space), NH48 (compact), NH-48 (hyphenated), NH 4 (ref:old) all find NH48 Bypass
    for q in ("NH 48", "NH48", "NH-48", "NH 4"):
        res = client.get(f"/api/v1/road-segments/search?q={q}&state_id={fix['state_id']}")
        assert res.status_code == 200
        items = res.get_json()["data"]["items"]
        assert len(items) == 1, f"Expected 1 grouped NH 48 corridor for q={q}, got {items}"
        assert items[0]["road_ref"] == "NH48"
        assert items[0]["segment_count"] == 2
        assert items[0]["state_name"] == "Maharashtra"
        assert items[0]["municipality_name"] == "Pune Municipal Corporation"

    # FC Road + Fergusson College Road + Ferguson College Road match Gokhale Path via alt_name
    for q in ("FC Road", "Fergusson College Road", "Ferguson College"):
        res = client.get(f"/api/v1/road-segments/search?q={q}")
        assert res.status_code == 200
        items = res.get_json()["data"]["items"]
        assert any(i["road_name"] == "Gopal Krushna Gokhale Path" for i in items), f"Failed for {q}"

    # JM Road + Marathi script match Jangli Maharaj Path
    for q in ("JM Road", "Jangli Maharaj", "जंगली महाराज"):
        res = client.get(f"/api/v1/road-segments/search?q={q}")
        assert res.status_code == 200
        items = res.get_json()["data"]["items"]
        assert items and items[0]["road_name"] == "Jangli Maharaj Path"

    # MG Road + Mahatma Gandhi match Mahatma Gandhi Marg
    for q in ("MG Road", "Mahatma Gandhi"):
        res = client.get(f"/api/v1/road-segments/search?q={q}")
        assert res.status_code == 200
        items = res.get_json()["data"]["items"]
        assert items and items[0]["road_name"] == "Mahatma Gandhi Marg"

    # Karve Road detects disconnected spatial portions (> 1.5 km apart) and location ranking returns distance_km
    karve = client.get("/api/v1/road-segments/search?q=Karve%20Road&lat=18.5085&lon=73.8325")
    assert karve.status_code == 200
    kitem = karve.get_json()["data"]["items"][0]
    assert kitem["has_disconnected_portions"] is True
    assert len(kitem["portions"]) == 2
    assert kitem["distance_km"] is not None and kitem["distance_km"] < 0.5

    # Batch highlight fetch by segment_ids works without bbox and returns GeoJSON FeatureCollection
    seg_ids_param = ",".join(kitem["segment_ids"])
    geom_res = client.get(f"/api/v1/road-segments?segment_ids={seg_ids_param}")
    assert geom_res.status_code == 200
    assert len(geom_res.get_json()["data"]["features"]) == 2

    # Segment detail exposes enriched metadata
    fc_seg_id = client.get("/api/v1/road-segments/search?q=FC%20Road").get_json()["data"]["items"][0]["segment_id"]
    det = client.get(f"/api/v1/road-segments/{fc_seg_id}")
    assert det.status_code == 200
    props = det.get_json()["data"]["segment"]["properties"]
    assert props["alt_name"] == "Ferguson College Road"
    assert props["name_mr"] == "गोपाळ कृष्ण गोखले पथ"
