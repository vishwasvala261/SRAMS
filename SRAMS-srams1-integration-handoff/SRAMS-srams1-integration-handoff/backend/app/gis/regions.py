"""
Verified target region registry & polygon validator for regional SRAMS activation.

Supports Pune Municipal Corporation (`pune-pmc`) via its verified 2022 municipal
boundary polygon (distinct from PCMC, Pune District, Pune Metropolitan Region,
and Cantonment enclaves) and allows repeatable future regional onboarding.
"""

import json
import os
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from shapely import make_valid, prepare as shapely_prepare, wkt as shapely_wkt
from shapely.geometry import MultiPolygon, Polygon, shape
from shapely.ops import unary_union
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.gis import AdminRegion, GisSourceMapping
from .boundaries import normalize_region_key
from .geometry_utils import line_bbox, project_to_metric

GIS_DATA_PACKAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
PMC_BOUNDARY_GEOJSON_PATH = os.path.join(GIS_DATA_PACKAGE_DIR, "pune_pmc_boundary.geojson")

PACKAGED_BOUNDARY_CATALOG = {
    "pune-pmc": PMC_BOUNDARY_GEOJSON_PATH,
}
PACKAGED_BOUNDARY_ALIASES = {
    "pune-pmc": "pune-pmc",
    "pmc": "pune-pmc",
    "pune_pmc": "pune-pmc",
    "pune municipal corporation": "pune-pmc",
}


@dataclass
class VerifiedTargetRegion:
    region_slug: str
    name: str
    region_type: str
    admin_level: int
    wkt_geometry: str
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float
    area_km2: float
    source: str
    source_system: str
    boundary_source_id: str
    country_code: str = "IN"
    state_name: Optional[str] = None
    state_lgd_code: Optional[str] = None
    district_name: Optional[str] = None
    district_lgd_code: Optional[str] = None
    osm_relation_id: Optional[int] = None
    lgd_code: Optional[str] = None
    existing_region_id: Optional[str] = None


def _validate_boundary_polygon(geom) -> Tuple[object, float]:
    """Validate and normalize a regional polygon and return `(valid_geom, area_km2)`."""
    if geom is None or geom.is_empty:
        raise ValueError("Target boundary geometry is empty.")
    if not geom.is_valid:
        geom = make_valid(geom)
    if not isinstance(geom, (Polygon, MultiPolygon)):
        parts = [g for g in getattr(geom, "geoms", []) if isinstance(g, (Polygon, MultiPolygon))]
        if not parts:
            raise ValueError(f"Target boundary must be Polygon/MultiPolygon, got {geom.geom_type}.")
        geom = unary_union(parts)
    if geom.is_empty or not geom.is_valid:
        raise ValueError("Target boundary geometry failed polygon validation.")

    projected, _from_utm, _epsg = project_to_metric(geom)
    area_km2 = round(float(projected.area) / 1_000_000.0, 3)
    if area_km2 <= 0.0:
        raise ValueError("Target boundary has zero projected metric area.")
    return geom, area_km2


def load_verified_geojson_region(
    geojson_path: str,
    region_slug: Optional[str] = None,
) -> VerifiedTargetRegion:
    """Load and validate an explicit GeoJSON municipal boundary asset (strictly no silent fallback)."""
    if not os.path.isfile(geojson_path):
        raise FileNotFoundError(
            f"Verified boundary file not found: {geojson_path}. "
            "Refusing to substitute district or rectangular fallback."
        )

    with open(geojson_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    features = payload.get("features") if isinstance(payload, dict) else None
    if not features:
        if isinstance(payload, dict) and payload.get("type") == "Feature":
            features = [payload]
        else:
            raise ValueError(f"Invalid GeoJSON boundary file: {geojson_path}")

    geoms = [shape(f["geometry"]) for f in features if f.get("geometry")]
    if not geoms:
        raise ValueError(f"No polygon geometries found in {geojson_path}")
    merged = unary_union(geoms) if len(geoms) > 1 else geoms[0]
    valid_geom, area_km2 = _validate_boundary_polygon(merged)
    min_lon, min_lat, max_lon, max_lat = line_bbox(valid_geom)

    props = dict(features[0].get("properties") or {})
    slug = str(region_slug or props.get("region_slug") or "").strip().lower()
    if not slug:
        slug = normalize_region_key(str(props.get("name") or os.path.basename(geojson_path)))
    name = str(props.get("name") or slug).strip()

    return VerifiedTargetRegion(
        region_slug=slug,
        name=name,
        region_type=str(props.get("region_type") or "municipality"),
        admin_level=int(props.get("admin_level") or 8),
        wkt_geometry=valid_geom.wkt,
        min_lon=min_lon,
        min_lat=min_lat,
        max_lon=max_lon,
        max_lat=max_lat,
        area_km2=area_km2,
        source=str(props.get("source") or "Verified GeoJSON Boundary"),
        source_system=str(props.get("source_system") or "verified_municipal_geojson"),
        boundary_source_id=str(props.get("boundary_source_id") or slug),
        country_code=str(props.get("country_code") or "IN"),
        state_name=props.get("state_name"),
        state_lgd_code=str(props["state_lgd_code"]) if props.get("state_lgd_code") else None,
        district_name=props.get("district_name"),
        district_lgd_code=str(props["district_lgd_code"]) if props.get("district_lgd_code") else None,
        osm_relation_id=int(props["osm_relation_id"]) if props.get("osm_relation_id") else None,
        lgd_code=str(props["lgd_code"]) if props.get("lgd_code") else None,
    )


def resolve_target_region(
    session: Optional[Session],
    region_identifier: str,
    boundary_geojson_path: Optional[str] = None,
) -> VerifiedTargetRegion:
    """
    Resolve a target region identifier (`pune-pmc`, GeoJSON path, region UUID, OSM relation ID,
    or verified `AdminRegion` name) strictly without substituting a larger parent boundary.
    """
    ident = str(region_identifier or "").strip()
    if not ident:
        raise ValueError("Target region identifier is required.")

    if boundary_geojson_path:
        return load_verified_geojson_region(boundary_geojson_path, region_slug=ident.lower())

    norm_ident = ident.lower()
    canonical_slug = PACKAGED_BOUNDARY_ALIASES.get(norm_ident)
    if canonical_slug and canonical_slug in PACKAGED_BOUNDARY_CATALOG:
        return load_verified_geojson_region(
            PACKAGED_BOUNDARY_CATALOG[canonical_slug], region_slug=canonical_slug
        )

    if session is None:
        raise RuntimeError("Database session required to look up non-packaged regions.")

    reg = session.get(AdminRegion, ident)
    if reg is None:
        # Check slug mapping table first
        mapped_id = session.scalar(
            select(GisSourceMapping.srams_id).where(
                GisSourceMapping.entity_type == "admin_region",
                GisSourceMapping.source_system == "srams_region_slug",
                GisSourceMapping.external_id == norm_ident,
            )
        )
        if mapped_id:
            reg = session.get(AdminRegion, mapped_id)

    if reg is None and ident.isdigit():
        reg = session.scalar(
            select(AdminRegion).where(AdminRegion.osm_relation_id == int(ident))
        )

    if reg is None:
        key = normalize_region_key(ident)
        candidates = session.execute(
            select(AdminRegion).where(AdminRegion.name_key == key)
        ).scalars().all()
        if len(candidates) == 1:
            reg = candidates[0]
        elif len(candidates) > 1:
            # Prefer municipality/subdistrict over district/state if ambiguous
            candidates.sort(key=lambda r: -(r.admin_level or 0))
            reg = candidates[0]

    if reg is None:
        raise LookupError(f"REGION_NOT_FOUND: No verified boundary found for '{ident}'.")

    geom = shapely_wkt.loads(reg.geometry)
    valid_geom, area_km2 = _validate_boundary_polygon(geom)
    shapely_prepare(valid_geom)

    return VerifiedTargetRegion(
        region_slug=norm_ident,
        name=reg.name,
        region_type=reg.region_type,
        admin_level=int(reg.admin_level or 8),
        wkt_geometry=valid_geom.wkt,
        min_lon=float(reg.min_lon),
        min_lat=float(reg.min_lat),
        max_lon=float(reg.max_lon),
        max_lat=float(reg.max_lat),
        area_km2=area_km2,
        source=reg.source,
        source_system="openstreetmap_relation" if reg.osm_relation_id else "admin_regions",
        boundary_source_id=str(reg.osm_relation_id or reg.region_id),
        country_code=reg.country_code,
        osm_relation_id=reg.osm_relation_id,
        lgd_code=reg.lgd_code,
        existing_region_id=reg.region_id,
    )
