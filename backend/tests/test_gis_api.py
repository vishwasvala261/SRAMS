"""End-to-end tests for `/api/v1/*` GIS REST APIs, MVT vector tiles, and report foundations."""

import io
import math

import mapbox_vector_tile
from PIL import Image
import pytest
from sqlalchemy import select

from app.gis.importer import NationalOsmImporter
from app.models.gis import AdminRegion, CitizenReport, RoadSegment
from app.routes import gis_routes
from tests.conftest import FakeDirectory
from tests.test_gis_pipeline import write_synthetic_pbf


def _seed_gis(app, database, tmp_path):
    pbf = str(tmp_path / "api_seed.osm.pbf")
    write_synthetic_pbf(pbf, include_removed_way=False)
    importer = NationalOsmImporter(
        database=database,
        work_dir=str(tmp_path / "work"),
        directory_service=FakeDirectory(source="live"),
        max_segment_length_m=100.0,
    )
    importer.run_import(pbf, batch_key="api_seed", resume=False)
    app.extensions["srams"]["config"].gis_privacy_storage_dir = str(tmp_path / "uploads")


def test_regions_and_children_endpoints(client, app, database, tmp_path):
    _seed_gis(app, database, tmp_path)

    res = client.get("/api/v1/regions?region_type=state")
    assert res.status_code == 200
    items = res.get_json()["data"]["items"]
    assert len(items) == 1 and items[0]["name"] == "Maharashtra"

    mh_id = items[0]["region_id"]
    children = client.get(f"/api/v1/regions/{mh_id}/children")
    assert children.status_code == 200
    child_items = children.get_json()["data"]["items"]
    assert [c["name"] for c in child_items] == ["Pune"]


def test_road_segments_bbox_and_search_and_summary(client, app, database, tmp_path):
    _seed_gis(app, database, tmp_path)
    # Missing or oversized bbox rejected (prevents national GeoJSON dump)
    assert client.get("/api/v1/road-segments").status_code == 400
    assert client.get("/api/v1/road-segments?bbox=68,6,97,37").status_code == 400

    res = client.get("/api/v1/road-segments?bbox=73.80,18.50,73.90,18.55")
    assert res.status_code == 200
    fc = res.get_json()["data"]
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) >= 4
    first_coord = fc["features"][0]["geometry"]["coordinates"][0]
    assert 73.0 < first_coord[0] < 75.0 and 18.0 < first_coord[1] < 19.0  # [lon, lat]

    search = client.get("/api/v1/road-segments/search?q=FC%20Road")
    assert search.status_code == 200
    found = search.get_json()["data"]["items"]
    assert len(found) >= 1
    seg_id = found[0]["segment_id"]

    detail = client.get(f"/api/v1/road-segments/{seg_id}")
    assert detail.status_code == 200
    assert detail.get_json()["data"]["segment"]["properties"]["state_name"] == "Maharashtra"

    summary = client.get("/api/v1/gis/summary").get_json()["data"]
    assert summary["total_segments"] == summary["unverified_segments"]
    assert summary["assessed_segments"] == 0
    assert summary["green_segments"] == 0


def test_gis_summary_returns_contract_for_admin_without_mapped_jurisdiction(client, monkeypatch):
    monkeypatch.setattr(
        gis_routes,
        "_resolve_staff_principal_from_request",
        lambda optional=True: {"role_type": "administration", "department_id": "MHPN-E2E"},
    )
    monkeypatch.setattr(gis_routes, "_extract_authorized_region_ids", lambda principal: [])

    response = client.get("/api/v1/gis/summary")

    assert response.status_code == 200
    assert response.get_json()["data"] == {
        "total_segments": 0,
        "total_road_length_km": 0.0,
        "assessed_segments": 0,
        "unverified_segments": 0,
        "green_segments": 0,
        "yellow_segments": 0,
        "red_segments": 0,
        "high_priority_segments": 0,
        "total_reports": 0,
    }


def test_nearest_road_segment_requires_scope_and_returns_metric_match(
    client, app, database, tmp_path, monkeypatch
):
    from shapely import wkt

    _seed_gis(app, database, tmp_path)
    with database.session() as session:
        segment = session.execute(
            select(RoadSegment).where(RoadSegment.active.is_(True)).limit(1)
        ).scalar_one()
        line = wkt.loads(segment.geometry)
        lon, lat = line.coords[0]
        region_id = (
            segment.municipality_region_id
            or segment.subdistrict_region_id
            or segment.district_region_id
            or segment.state_region_id
        )
        segment_id = segment.segment_id

    monkeypatch.setattr(
        gis_routes,
        "_resolve_staff_principal_from_request",
        lambda **kwargs: {"gis_scope": {"authorized_region_ids": [region_id]}},
    )
    response = client.get(
        f"/api/v1/road-segments/nearest?lat={lat}&lon={lon}&max_distance_m=35"
    )
    assert response.status_code == 200
    payload = response.get_json()["data"]
    assert payload["matched"] is True
    assert payload["segment"]["properties"]["segment_id"] == segment_id
    assert payload["distance_m"] <= 1.0


def test_vector_tile_generation_and_zoom_filtering(client, app, database, tmp_path):
    _seed_gis(app, database, tmp_path)

    # Invalid tile coords -> 400
    assert client.get("/api/v1/gis/tiles/5/999/12.mvt").status_code == 400

    # Tile covering Pune (73.84..73.86, 18.52) at z=5 (only primary roads shown!)
    def _xy(lon, lat, z):
        n = 1 << z
        x = int((lon + 180.0) / 360.0 * n)
        lat_rad = math.radians(lat)
        y = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
        return x, y

    nx, ny = _xy(73.8415, 18.5200, 5)
    nat_tile = client.get(f"/api/v1/gis/tiles/5/{nx}/{ny}.mvt")
    assert nat_tile.status_code == 200
    assert nat_tile.mimetype == "application/vnd.mapbox-vector-tile"
    decoded_nat = mapbox_vector_tile.decode(nat_tile.data)
    road_feats_nat = decoded_nat.get("road_segments", {}).get("features", [])
    assert road_feats_nat
    assert all(f["properties"]["highway"] == "primary" for f in road_feats_nat)

    # Detailed tile covering (73.8415, 18.5200) at z=14 (residential included!)
    dx, dy = _xy(73.8415, 18.5200, 14)
    det_tile = client.get(f"/api/v1/gis/tiles/14/{dx}/{dy}.mvt")
    assert det_tile.status_code == 200
    decoded_det = mapbox_vector_tile.decode(det_tile.data)
    road_feats_det = decoded_det.get("road_segments", {}).get("features", [])
    highways_det = {f["properties"]["highway"] for f in road_feats_det}
    assert "primary" in highways_det and "residential" in highways_det


def test_citizen_report_matching_duplicates_and_privacy_fail_closed(client, app, database, tmp_path):
    _seed_gis(app, database, tmp_path)

    # 1. Invalid GPS
    assert client.post("/api/v1/reports", json={"latitude": 99.0, "longitude": 73.84}).status_code == 400

    # 2. Low accuracy GPS preserved as unmatched_low_accuracy
    low_acc = client.post(
        "/api/v1/reports",
        json={"latitude": 18.5200, "longitude": 73.8410, "location_accuracy_m": 120.0},
    )
    assert low_acc.status_code == 201
    assert low_acc.get_json()["data"]["matching_status"] == "unmatched_low_accuracy"
    assert low_acc.get_json()["data"]["segment_id"] is None

    # 3. Far from any road -> unmatched_no_road
    no_road = client.post(
        "/api/v1/reports",
        json={"latitude": 18.6000, "longitude": 73.9500, "location_accuracy_m": 8.0},
    )
    assert no_road.status_code == 201
    assert no_road.get_json()["data"]["matching_status"] == "unmatched_no_road"

    # 4. Accurate report on FC Road with severe detection + valid image
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(120, 120, 120)).save(buf, format="JPEG")
    buf.seek(0)
    matched = client.post(
        "/api/v1/reports",
        data={
            "latitude": "18.52005",
            "longitude": "73.84070",
            "location_accuracy_m": "5.0",
            "image": (buf, "pothole.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert matched.status_code == 201
    mdata = matched.get_json()["data"]
    assert mdata["matching_status"] == "matched"
    assert mdata["privacy_status"] == "redacted"
    assert mdata["processed_image_storage_key"] is not None
    seg_id = mdata["segment_id"]

    # 5. Duplicate report near same point groups into same duplicate_group_id + failed privacy hides key
    dup = client.post(
        "/api/v1/reports",
        data={
            "latitude": "18.52006",
            "longitude": "73.84072",
            "location_accuracy_m": "6.0",
            "simulate_privacy_failure": "true",
            "image": (io.BytesIO(b"corrupt-or-raw"), "raw.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert dup.status_code == 201
    ddata = dup.get_json()["data"]
    assert ddata["duplicate_group_id"] == mdata["duplicate_group_id"]
    assert ddata["duplicate_of_report_id"] == mdata["report_id"]
    assert ddata["privacy_status"] == "failed"
    assert ddata["processed_image_storage_key"] is None

    # 6. Detection updates condition & priority
    det_res = client.post(
        "/api/v1/reports",
        json={
            "latitude": 18.52005,
            "longitude": 73.84070,
            "location_accuracy_m": 4.0,
            "detections": [{"damage_type": "pothole", "severity": "severe", "confidence": 0.92}],
        },
    )
    assert det_res.status_code == 201
    seg_payload = client.get(f"/api/v1/road-segments/{seg_id}").get_json()["data"]
    seg_detail = seg_payload["segment"]["properties"]
    assert seg_detail["condition"] == "red"
    assert seg_detail["maintenance_priority_score"] == pytest.approx(27.95)
    assert seg_detail["maintenance_priority"] == "low"
    assert seg_payload["rhi"]["rps_breakdown"]["engineer_score_e"] == 0.0
    assert seg_payload["rhi"]["rps_breakdown"]["model_severity_m"] == 85.0
    assert seg_payload["rhi"]["rps_breakdown"]["public_report_score_u"] == 25.0


def test_spa_gis_route_and_filtered_queries(client, app, database, tmp_path):
    """Verify SPA serving for `/gis` and condition/highway/region filters across GIS endpoints."""
    import os

    _seed_gis(app, database, tmp_path)

    # Verify built frontend dist/ serves `/gis` when present
    dist_index = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "dist", "index.html"
    )
    if os.path.isfile(dist_index):
        from unittest.mock import patch

        with patch("app.routes.web_routes._vite_is_running", return_value=False):
            res_spa = client.get("/gis")
        assert res_spa.status_code == 200
        assert b"SRAMS" in res_spa.data

    with database.session() as s:
        mh = s.scalars(select(AdminRegion).where(AdminRegion.name == "Maharashtra")).one()
        pune = s.scalars(select(AdminRegion).where(AdminRegion.name == "Pune")).one()
        mh_id, pune_id = mh.region_id, pune.region_id

    # State & district summary filters
    s_mh = client.get(f"/api/v1/gis/summary?state_id={mh_id}").get_json()["data"]
    s_pune = client.get(f"/api/v1/gis/summary?district_id={pune_id}").get_json()["data"]
    assert s_mh["total_segments"] > 0
    assert s_mh["total_segments"] == s_pune["total_segments"]

    # Highway & condition filtering on bbox and MVT
    prim = client.get(
        "/api/v1/road-segments?bbox=73.80,18.50,73.90,18.55&highway=primary&condition=grey"
    ).get_json()["data"]["features"]
    assert prim and all(
        f["properties"]["highway"] == "primary" and f["properties"]["condition"] == "grey"
        for f in prim
    )

    empty_red = client.get(
        "/api/v1/road-segments?bbox=73.80,18.50,73.90,18.55&condition=red"
    ).get_json()["data"]["features"]
    assert empty_red == []

    # Filtered MVT returns valid tile with zero features when filtered to red on unassessed data
    nx, ny = 22, 14
    red_tile = client.get(f"/api/v1/gis/tiles/5/{nx}/{ny}.mvt?condition=red")
    assert red_tile.status_code == 200
    decoded = mapbox_vector_tile.decode(red_tile.data)
    assert decoded.get("road_segments", {}).get("features", []) == []


def test_coverage_api_and_non_activated_cities_isolation(client, app, database, tmp_path):
    """Verify `/api/v1/gis/coverage` distinguishes active PMC from unactivated cities like Delhi & Mumbai."""
    import json
    from shapely.geometry import Polygon

    pbf = str(tmp_path / "cov_api.osm.pbf")
    write_synthetic_pbf(pbf, include_removed_way=False)
    pmc_geojson = str(tmp_path / "pmc_cov.geojson")
    poly = Polygon(
        [(73.835, 18.510), (73.855, 18.510), (73.855, 18.530), (73.835, 18.530), (73.835, 18.510)]
    )
    with open(pmc_geojson, "w", encoding="utf-8") as fh:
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
        work_dir=str(tmp_path / "work_cov"),
        directory_service=FakeDirectory(source="live"),
        max_segment_length_m=100.0,
    )
    importer.import_region(
        region_identifier="pune-pmc",
        pbf_path=pbf,
        batch_key="cov_seed",
        boundary_geojson_path=pmc_geojson,
    )

    # Full active list returns Pune PMC
    all_cov = client.get("/api/v1/gis/coverage?include_geometry=1")
    assert all_cov.status_code == 200
    all_data = all_cov.get_json()["data"]
    assert all_data["total_active_regions"] == 1
    assert all_data["active_regions"][0]["region_slug"] == "pune-pmc"
    assert all_data["active_regions"][0]["road_geometry_available"] is True
    assert all_data["active_regions"][0]["geometry"]["type"] in {"Polygon", "MultiPolygon"}

    # Bbox inside Pune -> active coverage true
    pune_cov = client.get("/api/v1/gis/coverage?bbox=73.838,18.515,73.848,18.525")
    assert pune_cov.status_code == 200
    assert pune_cov.get_json()["data"]["viewport_in_coverage"] is True

    # Mumbai bbox & Delhi bbox -> active_regions empty (no false SRAMS coverage!)
    for city_bbox, tile_path in [
        ("72.80,18.90,72.95,19.15", "/api/v1/gis/tiles/13/5754/3650.mvt"),  # Mumbai
        ("77.10,28.55,77.30,28.70", "/api/v1/gis/tiles/13/5852/3417.mvt"),  # Delhi
    ]:
        cov = client.get(f"/api/v1/gis/coverage?bbox={city_bbox}")
        assert cov.status_code == 200
        assert cov.get_json()["data"]["viewport_in_coverage"] is False
        assert cov.get_json()["data"]["active_regions"] == []

        city_segs = client.get(f"/api/v1/road-segments?bbox={city_bbox}")
        assert city_segs.status_code == 200
        assert city_segs.get_json()["data"]["features"] == []

        city_tile = client.get(tile_path)
        assert city_tile.status_code == 200
        decoded_city = mapbox_vector_tile.decode(city_tile.data)
        assert decoded_city.get("road_segments", {}).get("features", []) == []

    # Invalid bbox rejected with 400
    assert client.get("/api/v1/gis/coverage?bbox=bad,bbox").status_code == 400


def test_batch_segments_and_report_preview_privacy_and_negative_accuracy(client, app, database, tmp_path):
    _seed_gis(app, database, tmp_path)

    # Reject negative GPS accuracy
    neg_acc = client.post(
        "/api/v1/reports",
        json={"latitude": 18.52, "longitude": 73.841, "location_accuracy_m": -5.0},
    )
    assert neg_acc.status_code == 400

    # Batch endpoint fetches valid segment UUIDs via POST body (avoids long GET URL limits)
    search = client.get("/api/v1/road-segments/search?q=FC%20Road").get_json()["data"]["items"]
    seg_id = search[0]["segment_id"]
    batch_res = client.post("/api/v1/road-segments/batch", json={"segment_ids": [seg_id]})
    assert batch_res.status_code == 200
    assert batch_res.get_json()["data"]["meta"]["count"] == 1

    # Valid image upload produces EXIF-stripped JPEG served via /preview while failed image returns 404
    buf = io.BytesIO()
    Image.new("RGB", (24, 24), color=(180, 40, 40)).save(buf, format="JPEG")
    ok_rep = client.post(
        "/api/v1/reports",
        data={
            "latitude": "18.5200",
            "longitude": "73.8415",
            "location_accuracy_m": "8.0",
            "image": (io.BytesIO(buf.getvalue()), "road.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert ok_rep.status_code == 201
    rep_id = ok_rep.get_json()["data"]["report_id"]
    prev = client.get(f"/api/v1/reports/{rep_id}/preview")
    assert prev.status_code == 200
    assert prev.mimetype == "image/jpeg"

    # Simulated privacy failure -> preview endpoint refuses (404), original never leaked
    fail_rep = client.post(
        "/api/v1/reports",
        data={
            "latitude": "18.5200",
            "longitude": "73.8415",
            "simulate_privacy_failure": "true",
            "image": (io.BytesIO(buf.getvalue()), "raw.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert fail_rep.status_code == 201
    fail_id = fail_rep.get_json()["data"]["report_id"]
    assert client.get(f"/api/v1/reports/{fail_id}/preview").status_code == 404

