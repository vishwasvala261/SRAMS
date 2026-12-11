"""Tests for PBF streaming reader, boundary assembly, segmentation, and resumable import."""

import os
import struct
import zlib

import pytest
from sqlalchemy import func, select

from app.gis.importer import NationalOsmImporter
from app.gis.pbf_reader import (
    PBF_CLASSES,
    iter_node_coordinate_batches,
    iter_ways_and_relations,
    read_pbf_header,
)
from app.gis.segmentation import (
    ExtractedRoadWay,
    compute_junction_nodes,
    segment_road_network,
)
from app.models.gis import (
    AdminRegion,
    CitizenReport,
    GisImportBatch,
    RoadAssessment,
    RoadSegment,
    RoadSegmentSource,
)
from tests.conftest import FakeDirectory


def _pack_blob(blob_type: str, raw_msg_bytes: bytes) -> bytes:
    blob = PBF_CLASSES["Blob"]()
    blob.raw_size = len(raw_msg_bytes)
    blob.zlib_data = zlib.compress(raw_msg_bytes)
    blob_bytes = blob.SerializeToString()

    bh = PBF_CLASSES["BlobHeader"]()
    bh.type = blob_type
    bh.datasize = len(blob_bytes)
    bh_bytes = bh.SerializeToString()
    return struct.pack("!I", len(bh_bytes)) + bh_bytes + blob_bytes


def write_synthetic_pbf(path: str, include_removed_way: bool = True) -> None:
    """Create a valid `.osm.pbf` containing India -> Maharashtra -> Pune + sample roads."""
    hb = PBF_CLASSES["HeaderBlock"]()
    hb.required_features.extend(["OsmSchema-V0.6", "DenseNodes"])
    hb.writingprogram = "srams-test"
    hb.osmosis_replication_sequence_number = 4242

    pb = PBF_CLASSES["PrimitiveBlock"]()
    pb.granularity = 100
    pb.lat_offset = 0
    pb.lon_offset = 0

    strings = [
        "",
        "boundary",
        "administrative",
        "admin_level",
        "name",
        "2",
        "4",
        "5",
        "6",
        "India",
        "Maharashtra",
        "Pune",
        "highway",
        "primary",
        "residential",
        "proposed",
        "footway",
        "FC Road",
        "Lane 1",
        "Underpass Street",
        "Bridge Overpass",
        "outer",
        "surface",
        "asphalt",
        "bridge",
        "yes",
        "layer",
        "1",
    ]
    sidx = {s: i for i, s in enumerate(strings)}
    for s in strings:
        pb.stringtable.s.append(s.encode("utf-8"))

    # Nodes (lon, lat around Pune 73.84..73.87, 18.51..18.54)
    nodes = [
        # Boundary boxes (India outer, MH outer, Pune outer)
        (1, 68.0, 6.5),
        (2, 97.5, 6.5),
        (3, 97.5, 37.5),
        (4, 68.0, 37.5),
        (5, 72.6, 15.6),
        (6, 80.9, 15.6),
        (7, 80.9, 22.1),
        (8, 72.6, 22.1),
        (9, 73.70, 18.40),
        (10, 74.05, 18.40),
        (11, 74.05, 18.65),
        (12, 73.70, 18.65),
        # Long primary road (~350m east-west) + T-junction at node 102
        (101, 73.8400, 18.5200),
        (102, 73.8415, 18.5200),  # ~158m from 101 -> shared junction
        (103, 73.8435, 18.5200),  # ~211m from 102 -> split into >2 pieces <= 100m
        # Side residential street joining at 102
        (104, 73.8415, 18.5210),
        # Underpass & crossing bridge (no shared node -> must NOT treat as junction!)
        (105, 73.8500, 18.5250),
        (106, 73.8520, 18.5250),
        (107, 73.8510, 18.5240),
        (108, 73.8510, 18.5260),
        # Footway & proposed road & removable way
        (109, 73.8550, 18.5300),
        (110, 73.8560, 18.5300),
        (111, 73.8570, 18.5300),
        (112, 73.8580, 18.5300),
        (113, 73.8600, 18.5310),
        (114, 73.8610, 18.5310),
    ]

    grp_nodes = pb.primitivegroup.add()
    prev_id, prev_lat, prev_lon = 0, 0, 0
    for nid, lon, lat in nodes:
        lat_e7 = int(round(lat * 1e7))
        lon_e7 = int(round(lon * 1e7))
        grp_nodes.dense.id.append(nid - prev_id)
        grp_nodes.dense.lat.append(lat_e7 - prev_lat)
        grp_nodes.dense.lon.append(lon_e7 - prev_lon)
        prev_id, prev_lat, prev_lon = nid, lat_e7, lon_e7

    def add_way(grp, wid, nids, tag_pairs):
        w = grp.ways.add()
        w.id = wid
        for k, v in tag_pairs:
            w.keys.append(sidx[k])
            w.vals.append(sidx[v])
        p = 0
        for nid in nids:
            w.refs.append(nid - p)
            p = nid

    grp_ways = pb.primitivegroup.add()
    # Boundary ways
    add_way(grp_ways, 1001, [1, 2, 3, 4, 1], [])
    add_way(grp_ways, 1002, [5, 6, 7, 8, 5], [])
    add_way(grp_ways, 1003, [9, 10, 11, 12, 9], [])
    # Roads
    add_way(
        grp_ways,
        2001,
        [101, 102, 103],
        [("highway", "primary"), ("name", "FC Road"), ("surface", "asphalt")],
    )
    add_way(
        grp_ways,
        2002,
        [102, 104],
        [("highway", "residential"), ("name", "Lane 1")],
    )
    add_way(
        grp_ways,
        2003,
        [105, 106],
        [("highway", "residential"), ("name", "Underpass Street")],
    )
    add_way(
        grp_ways,
        2004,
        [107, 108],
        [("highway", "primary"), ("name", "Bridge Overpass"), ("bridge", "yes"), ("layer", "1")],
    )
    add_way(grp_ways, 2005, [109, 110], [("highway", "footway")])
    add_way(grp_ways, 2006, [111, 112], [("highway", "proposed")])
    if include_removed_way:
        add_way(grp_ways, 2007, [113, 114], [("highway", "residential"), ("name", "Lane 1")])

    grp_rels = pb.primitivegroup.add()

    def add_rel(rid, way_id, level, name):
        r = grp_rels.relations.add()
        r.id = rid
        for k, v in [("boundary", "administrative"), ("admin_level", level), ("name", name)]:
            r.keys.append(sidx[k])
            r.vals.append(sidx[v])
        r.roles_sid.append(sidx["outer"])
        r.memids.append(way_id)
        r.types.append(1)  # WAY

    add_rel(9001, 1001, "2", "India")
    add_rel(9002, 1002, "4", "Maharashtra")
    add_rel(9003, 1003, "5", "Pune")

    with open(path, "wb") as fh:
        fh.write(_pack_blob("OSMHeader", hb.SerializeToString()))
        fh.write(_pack_blob("OSMData", pb.SerializeToString()))


def test_pbf_streaming_reader_decodes_coords_ways_and_relations(tmp_path):
    pbf = str(tmp_path / "sample.osm.pbf")
    write_synthetic_pbf(pbf)

    hdr = read_pbf_header(pbf)
    assert hdr["replication_sequence"] == 4242

    ways = []
    rels = []
    for kind, obj in iter_ways_and_relations(pbf):
        if kind == "way":
            ways.append(obj)
        else:
            rels.append(obj)
    assert len(ways) == 10
    assert len(rels) == 3

    total_nodes = sum(len(ids) for ids, _lon, _lat in iter_node_coordinate_batches(pbf))
    assert total_nodes == 26


def test_segmentation_respects_junctions_bridges_and_max_length():
    ways = [
        # ~370m road with junction at node 2
        ExtractedRoadWay(
            osm_way_id=1,
            node_ids=[1, 2, 3],
            coords=[(73.8400, 18.5200), (73.8415, 18.5200), (73.8435, 18.5200)],
            tags={"highway": "primary", "name": "FC Road"},
        ),
        ExtractedRoadWay(
            osm_way_id=2,
            node_ids=[2, 4],
            coords=[(73.8415, 18.5200), (73.8415, 18.5210)],
            tags={"highway": "residential", "name": "Side St"},
        ),
        # Bridge crossing without shared node -> 1 edge, NOT split at geometric intersection
        ExtractedRoadWay(
            osm_way_id=3,
            node_ids=[10, 11],
            coords=[(73.8408, 18.5196), (73.8408, 18.5204)],
            tags={"highway": "secondary", "bridge": "yes", "layer": "1"},
        ),
    ]
    junctions = compute_junction_nodes(ways)
    assert junctions == {2}

    segs = segment_road_network(ways, max_segment_length_m=100.0)
    assert len(segs) >= 6
    assert all(s.segment_length_m <= 100.5 for s in segs)
    assert all(s.condition == "grey" and s.assessment_status == "unverified" for s in segs)

    # Stability: second run yields exact same deterministic keys
    segs2 = segment_road_network(ways, max_segment_length_m=100.0)
    assert [s.segment_key for s in segs] == [s.segment_key for s in segs2]


def test_national_importer_hierarchy_lgd_idempotency_and_history_preservation(database, tmp_path):
    pbf = str(tmp_path / "india_test.osm.pbf")
    work = str(tmp_path / "work")
    write_synthetic_pbf(pbf, include_removed_way=True)

    importer = NationalOsmImporter(
        database=database,
        work_dir=work,
        directory_service=FakeDirectory(source="live"),
        max_segment_length_m=100.0,
    )
    res1 = importer.run_import(pbf, batch_key="test_run", resume=False)
    assert res1["status"] == "completed"
    assert res1["boundaries"]["inserted_regions"] == 3
    assert res1["coverage"]["total_active_segments"] > 0

    with database.session() as s:
        pune = s.scalars(select(AdminRegion).where(AdminRegion.name == "Pune")).one()
        mh = s.scalars(select(AdminRegion).where(AdminRegion.name == "Maharashtra")).one()
        india = s.scalars(select(AdminRegion).where(AdminRegion.name == "India")).one()
        assert mh.parent_region_id == india.region_id
        assert pune.parent_region_id == mh.region_id
        assert mh.lgd_code == "27" and mh.lgd_match_status == "verified"
        assert pune.lgd_code == "490" and pune.lgd_match_status == "verified"

        # Proposed (2006) and footway (2005) excluded from motorable layer
        way_ids = set(s.scalars(select(RoadSegment.primary_osm_way_id)).all())
        assert 2005 not in way_ids and 2006 not in way_ids
        assert {2001, 2002, 2003, 2004, 2007}.issubset(way_ids)

        # Attach historical report & assessment onto a segment from way 2007 before re-import removes 2007
        seg_2007 = s.scalars(select(RoadSegment).where(RoadSegment.primary_osm_way_id == 2007)).first()
        seg_2001 = s.scalars(select(RoadSegment).where(RoadSegment.primary_osm_way_id == 2001)).first()
        seg_2001_id = seg_2001.segment_id
        s.add(CitizenReport(segment_id=seg_2007.segment_id, latitude=18.531, longitude=73.8605))
        s.add(
            RoadAssessment(
                segment_id=seg_2007.segment_id,
                condition="red",
                assessment_status="verified",
                evidence_count=1,
                unique_damage_count=1,
            )
        )
        s.commit()

    # Re-import without way 2007 -> way 2007 archived (not deleted), 2001 keeps UUID, history preserved
    write_synthetic_pbf(pbf, include_removed_way=False)
    res2 = importer.run_import(pbf, batch_key="test_run_2", resume=False)
    assert res2["status"] == "completed"
    assert res2["run_counts"]["archived_segments"] >= 1

    with database.session() as s:
        seg_2001_after = s.get(RoadSegment, seg_2001_id)
        assert seg_2001_after is not None and seg_2001_after.geometry_version == 2
        archived = s.scalars(select(RoadSegment).where(RoadSegment.primary_osm_way_id == 2007)).all()
        assert archived and all(not a.active for a in archived)
        assert s.scalar(select(func.count()).select_from(CitizenReport)) == 1
        assert s.scalar(select(func.count()).select_from(RoadAssessment)) == 1
        assert s.scalar(select(func.count()).select_from(RoadSegmentSource)) >= 5
        assert s.scalar(select(func.count()).select_from(GisImportBatch)) == 2


def test_pbf_reader_matches_gdal_ogr_reference(tmp_path):
    """Independently cross-check our streaming PBF reader against GDAL/OGR (`pyogrio`)."""
    import pandas as pd
    import pyogrio
    from shapely.geometry import LineString

    pbf = str(tmp_path / "ogr_cross_check.osm.pbf")
    write_synthetic_pbf(pbf, include_removed_way=False)

    # Read via GDAL/OGR OSM driver
    ogr_df = pyogrio.read_dataframe(pbf, layer="lines")
    ogr_by_id = {int(row["osm_id"]): row for _, row in ogr_df.iterrows()}

    # Read via SRAMS streaming PBF reader
    node_map = {}
    for ids, lon_e7, lat_e7 in iter_node_coordinate_batches(pbf):
        for nid, x, y in zip(ids, lon_e7, lat_e7):
            node_map[int(nid)] = (float(x) * 1e-7, float(y) * 1e-7)

    ways = {
        obj.osm_way_id: obj
        for kind, obj in iter_ways_and_relations(pbf)
        if kind == "way" and "highway" in obj.tags
    }

    assert set(ogr_by_id.keys()) == set(ways.keys())
    for wid, way in ways.items():
        ogr_row = ogr_by_id[wid]
        assert way.tags.get("highway") == ogr_row["highway"]
        ogr_name = None if pd.isna(ogr_row["name"]) else ogr_row["name"]
        assert way.tags.get("name") == ogr_name
        pbf_line = LineString([node_map[nid] for nid in way.node_ids])
        assert pbf_line.equals_exact(ogr_row.geometry, tolerance=1e-6)


def test_boundary_audit_india_rules():
    """Verify India-specific UT classification, admin_level mapping, foreign rejection, and clipped gap recovery."""
    from app.gis.boundaries import assemble_boundary_relation
    from app.gis.pbf_reader import OsmRelationMember, OsmRelationRecord

    box_coords = [(72.8, 20.3), (73.0, 20.3), (73.0, 20.5), (72.8, 20.5), (72.8, 20.3)]
    # Single small clipped gap (0.01 deg) simulating Geofabrik border clip
    clipped_coords = [(95.0, 27.0), (95.5, 27.0), (95.5, 27.5), (95.0, 27.5), (95.01, 27.0)]

    way_lookup = {1: box_coords, 2: clipped_coords}

    # 1. UT Dadra & Nagar Haveli and Daman & Diu classified as union_territory
    ut_rel = OsmRelationRecord(
        osm_relation_id=1952530,
        members=[OsmRelationMember("way", 1, "outer")],
        tags={
            "boundary": "administrative",
            "admin_level": "4",
            "name": "Dadra and Nagar Haveli and Daman and Diu",
            "ISO3166-2": "IN-DH",
        },
    )
    ut_reg, ut_err = assemble_boundary_relation(ut_rel, way_lookup, india_only=True)
    assert ut_err is None and ut_reg.region_type == "union_territory"

    # 2. Foreign Bangladesh division rejected
    bd_rel = OsmRelationRecord(
        osm_relation_id=3921211,
        members=[OsmRelationMember("way", 1, "outer")],
        tags={"boundary": "administrative", "admin_level": "4", "name": "Rangpur Division", "ISO3166-2": "BD-F"},
    )
    bd_reg, bd_err = assemble_boundary_relation(bd_rel, way_lookup, india_only=True)
    assert bd_reg is None and bd_err == "non_india_state_or_province"

    # 3. Level 5 -> district, Level 6 -> subdistrict
    dist_rel = OsmRelationRecord(
        osm_relation_id=501,
        members=[OsmRelationMember("way", 1, "outer")],
        tags={"boundary": "administrative", "admin_level": "5", "name": "Pune"},
    )
    sub_rel = OsmRelationRecord(
        osm_relation_id=601,
        members=[OsmRelationMember("way", 1, "outer")],
        tags={"boundary": "administrative", "admin_level": "6", "name": "Haveli"},
    )
    assert assemble_boundary_relation(dist_rel, way_lookup)[0].region_type == "district"
    assert assemble_boundary_relation(sub_rel, way_lookup)[0].region_type == "subdistrict"

    # 4. Clipped single-gap boundary recovered with explicit clipped_border_closed status
    ar_rel = OsmRelationRecord(
        osm_relation_id=2027346,
        members=[OsmRelationMember("way", 2, "outer")],
        tags={"boundary": "administrative", "admin_level": "4", "name": "Arunachal Pradesh", "ISO3166-2": "IN-AR"},
    )
    ar_reg, ar_err = assemble_boundary_relation(ar_rel, way_lookup, india_only=True)
    assert ar_err is None and ar_reg.verification_status == "clipped_border_closed"


def test_mysql_tablespace_verifier_requires_explicit_directory_and_mysql(database, tmp_path):
    from app.gis.mysql_tablespace import verify_mysql_external_tablespace

    with pytest.raises(RuntimeError, match="external tablespace directory is required"):
        verify_mysql_external_tablespace(database)

    with pytest.raises(RuntimeError, match="Expected MySQL dialect"):
        verify_mysql_external_tablespace(database, str(tmp_path / "mysql-data"))


def test_verified_pune_pmc_boundary_excludes_cantonments_and_pcmc():
    from shapely import wkt as shapely_wkt
    from shapely.geometry import Point
    from app.gis.regions import PMC_BOUNDARY_GEOJSON_PATH, resolve_target_region

    pmc = resolve_target_region(session=None, region_identifier="pune-pmc")
    assert pmc.region_slug == "pune-pmc"
    assert pmc.name == "Pune Municipal Corporation"
    assert pmc.region_type == "municipality"
    assert 490.0 <= pmc.area_km2 <= 530.0  # ~506.905 km^2 expanded 2022 limits

    geom = shapely_wkt.loads(pmc.wkt_geometry)
    assert geom.contains(Point(73.8548, 18.5236))  # Shivajinagar / PMC HQ
    assert geom.contains(Point(73.9800, 18.5800))  # Wagholi merged 2021
    assert not geom.contains(Point(73.8820, 18.5130))  # Pune Cantonment enclave excluded
    assert not geom.contains(Point(73.8410, 18.5670))  # Khadki Cantonment excluded
    assert not geom.contains(Point(73.7997, 18.6298))  # PCMC excluded
    assert not geom.contains(Point(73.7389, 18.5913))  # Mulshi/Hinjawadi excluded

    with pytest.raises(FileNotFoundError):
        resolve_target_region(
            session=None,
            region_identifier="pune-pmc",
            boundary_geojson_path=PMC_BOUNDARY_GEOJSON_PATH + ".missing.geojson",
        )


def test_clipping_regional_import_stability_and_history_preservation(database, tmp_path):
    """
    Verify selective clipped regional import:
    - clips crossing roads strictly to target municipal boundary (with cantonment hole excluded),
    - splits in metric UTM CRS and initializes unverified GREY segments,
    - preserves persistent UUIDs, assessments, and citizen reports on re-import.
    """
    import json
    from shapely import wkt as shapely_wkt
    from shapely.geometry import Polygon

    pbf = str(tmp_path / "pmc_clip_test.osm.pbf")
    work = str(tmp_path / "work")
    write_synthetic_pbf(pbf, include_removed_way=False)

    # Outer box covers central FC Road / JM Road in synthetic PBF, with an inner cutout box
    clipped_geojson = str(tmp_path / "synthetic_pmc.geojson")
    poly = Polygon(
        [(73.8380, 18.5150), (73.8480, 18.5150), (73.8480, 18.5260), (73.8380, 18.5260), (73.8380, 18.5150)],
        holes=[
            [(73.8425, 18.5190), (73.8450, 18.5190), (73.8450, 18.5215), (73.8425, 18.5215), (73.8425, 18.5190)]
        ],
    )
    with open(clipped_geojson, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {
                            "region_slug": "pune-pmc",
                            "name": "Pune Municipal Corporation",
                            "region_type": "municipality",
                            "admin_level": 8,
                            "state_name": "Maharashtra",
                            "district_name": "Pune",
                        },
                        "geometry": poly.__geo_interface__,
                    }
                ],
            },
            fh,
        )

    importer = NationalOsmImporter(
        database=database,
        work_dir=work,
        directory_service=FakeDirectory(source="live"),
        max_segment_length_m=100.0,
    )
    res1 = importer.import_region(
        region_identifier="pune-pmc",
        pbf_path=pbf,
        batch_key="clip_test",
        boundary_geojson_path=clipped_geojson,
    )
    assert res1["status"] == "completed"
    assert res1["run_counts"]["inserted_segments"] > 0

    with database.session() as s:
        segs = s.scalars(select(RoadSegment).where(RoadSegment.active.is_(True))).all()
        assert segs
        # Way 2004 (18.55, far north of box) must NOT leak inside clipped municipality
        assert all(seg.primary_osm_way_id != 2004 for seg in segs)
        # Every segment centroid stays inside the clipped polygon (including outside inner hole)
        for seg in segs:
            line = shapely_wkt.loads(seg.geometry)
            assert poly.buffer(1e-7).contains(line)
            assert seg.condition == "grey" and seg.assessment_status == "unverified"
            assert seg.municipality_region_id == res1["target_region"]["region_id"]

        first_seg_id = segs[0].segment_id
        s.add(CitizenReport(segment_id=first_seg_id, latitude=18.5200, longitude=73.8410))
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

    # Re-import same region -> zero duplicates, identical segment UUIDs & history intact
    res2 = importer.import_region(
        region_identifier="pune-pmc",
        pbf_path=pbf,
        batch_key="clip_test",
        boundary_geojson_path=clipped_geojson,
    )
    assert res2["run_counts"]["inserted_segments"] == 0
    assert res2["run_counts"]["updated_segments"] == res1["run_counts"]["inserted_segments"]
    with database.session() as s:
        preserved = s.get(RoadSegment, first_seg_id)
        assert preserved is not None and preserved.active is True
        assert s.scalar(select(func.count()).select_from(CitizenReport)) == 1
        assert s.scalar(select(func.count()).select_from(RoadAssessment)) == 1


def test_mysql_migration_injects_configured_data_directory_and_splits_statements(tmp_path):
    from app.gis.migrate import MIGRATIONS_DIR, _inject_external_data_directory, _split_sql_statements

    with open(os.path.join(MIGRATIONS_DIR, "009_national_gis_schema.sql"), "r", encoding="utf-8") as fh:
        sql_002 = fh.read()
    with open(os.path.join(MIGRATIONS_DIR, "010_regional_activation.sql"), "r", encoding="utf-8") as fh:
        sql_003 = fh.read()

    target_dir = tmp_path / "mysql-data"
    rewritten = _inject_external_data_directory(sql_002, str(target_dir))

    with pytest.raises(ValueError, match="absolute path"):
        _inject_external_data_directory(sql_002, "relative/mysql-data")

    stmts_002 = _split_sql_statements(rewritten)
    stmts_003 = _split_sql_statements(sql_003)
    assert len(stmts_002) == 10
    expected_dir = str(target_dir).replace(chr(92), "/")
    assert sum(1 for s in stmts_002 if f"DATA DIRECTORY='{expected_dir}'" in s) == 3
    assert any("PREPARE stmt_act" in s for s in stmts_003)
    assert not any(s.upper().startswith("USE ") for s in stmts_002 + stmts_003)


