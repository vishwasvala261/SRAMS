"""
Configurable OSM tag and highway classification normalizer for hosted API ingestion.

Explicitly handles OpenStreetMap lifecycle tags (`proposed`, `construction`, `abandoned`,
`disused`, `razed`, `planned`), preserves all original OSM tags without discarding
unfamiliar classifications, and separates active motorable/non-motorable layers cleanly.
"""

from dataclasses import dataclass, field
import json
from typing import Any, Dict, FrozenSet, Optional, Tuple

from ..constants import (
    ALL_EXTRACTABLE_HIGHWAY_CLASSES,
    EXCLUDED_HIGHWAY_STATUSES,
    classify_network_layer,
)
from ..search_normalizer import build_way_metadata_fields
from ..segmentation import _parse_optional_int, _parse_optional_width_m

LIFECYCLE_TAG_KEYS: Tuple[str, ...] = (
    "proposed:highway",
    "construction:highway",
    "abandoned:highway",
    "disused:highway",
    "razed:highway",
)

MOTORABLE_FILTER_CLAUSE = (
    "highway in ("
    "motorway, motorway_link, trunk, trunk_link, primary, primary_link, "
    "secondary, secondary_link, tertiary, tertiary_link, unclassified, "
    "residential, living_street, service, road"
    ") and geometry:line"
)

ALL_ROADS_FILTER_CLAUSE = (
    "highway=* and geometry:line and not highway in ("
    "proposed, abandoned, construction, disused, razed, planned"
    ")"
)


@dataclass
class HighwayPolicy:
    include_non_motorable: bool = True
    include_unfamiliar_highways: bool = True
    excluded_statuses: FrozenSet[str] = field(default_factory=lambda: EXCLUDED_HIGHWAY_STATUSES)

    def to_ohsome_filter(self) -> str:
        if not self.include_non_motorable and not self.include_unfamiliar_highways:
            return MOTORABLE_FILTER_CLAUSE
        return ALL_ROADS_FILTER_CLAUSE


@dataclass(frozen=True)
class NormalizedOsmWay:
    osm_type: str
    osm_id: int
    highway: str
    network_layer: str
    road_name: Optional[str]
    road_ref: Optional[str]
    surface: Optional[str]
    smoothness: Optional[str]
    width_m: Optional[float]
    lanes: Optional[int]
    maxspeed: Optional[str]
    oneway: Optional[str]
    access: Optional[str]
    bridge: Optional[str]
    tunnel: Optional[str]
    layer: Optional[int]
    service_type: Optional[str]
    raw_tags_json: str
    edit_timestamp: Optional[str]
    osm_version: Optional[int]
    minor_version: Optional[int]
    search_metadata: Optional[Dict[str, object]]


def coerce_tags_dict(raw_tags: Any) -> Dict[str, str]:
    """Convert GeoParquet map-of-pairs `[(k, v), ...]` or dict into normalized `{str: str}`."""
    if not raw_tags:
        return {}
    if isinstance(raw_tags, dict):
        items = raw_tags.items()
    elif isinstance(raw_tags, (list, tuple)):
        items = raw_tags
    else:
        return {}
    out: Dict[str, str] = {}
    for pair in items:
        if not isinstance(pair, (list, tuple)) or len(pair) < 2:
            continue
        k, v = pair[0], pair[1]
        if k is None or v is None:
            continue
        ks = str(k).strip()
        vs = str(v).strip()
        if ks and vs:
            out[ks] = vs
    return out


def classify_lifecycle_exclusion(tags: Dict[str, str], policy: HighwayPolicy) -> Optional[str]:
    """Return an explicit exclusion reason if the OSM feature is non-active/excluded, else None."""
    hw = str(tags.get("highway", "")).strip().lower()
    if not hw:
        for lkey in LIFECYCLE_TAG_KEYS:
            if tags.get(lkey):
                return f"lifecycle:{lkey}"
        return "missing_highway_tag"

    if hw in policy.excluded_statuses:
        return f"lifecycle_highway:{hw}"

    # Ways tagged highway=road/primary etc. paired with an explicit non-active lifecycle tag
    for status in policy.excluded_statuses:
        if str(tags.get(status, "")).strip().lower() in {"yes", "true", "1"}:
            return f"lifecycle_flag:{status}"

    if not policy.include_non_motorable and classify_network_layer(hw) != "motorable":
        if hw in ALL_EXTRACTABLE_HIGHWAY_CLASSES:
            return f"policy_non_motorable:{hw}"
        if not policy.include_unfamiliar_highways:
            return f"policy_unfamiliar:{hw}"

    if hw not in ALL_EXTRACTABLE_HIGHWAY_CLASSES and not policy.include_unfamiliar_highways:
        return f"policy_unfamiliar:{hw}"

    return None


def normalize_osm_feature(
    *,
    osm_type: str,
    osm_id: int,
    raw_tags: Any,
    edit_timestamp: Optional[str] = None,
    osm_version: Optional[int] = None,
    minor_version: Optional[int] = None,
    policy: Optional[HighwayPolicy] = None,
) -> Tuple[Optional[NormalizedOsmWay], Optional[str]]:
    """
    Normalize raw OSM tags into a SRAMS-compatible `NormalizedOsmWay` (or rejection reason).
    Original OSM tags are preserved verbatim inside `raw_tags_json`.
    """
    active_policy = policy or HighwayPolicy()
    tags = coerce_tags_dict(raw_tags)
    reason = classify_lifecycle_exclusion(tags, active_policy)
    if reason is not None:
        return None, reason

    hw_raw = str(tags["highway"]).strip().lower()[:40]
    layer_name = classify_network_layer(hw_raw)

    road_name = (
        tags.get("name")
        or tags.get("name:en")
        or tags.get("official_name")
        or tags.get("alt_name")
        or None
    )
    if road_name:
        road_name = str(road_name).strip()[:255] or None

    preserved_json = json.dumps(tags, ensure_ascii=False, sort_keys=True)
    search_meta = build_way_metadata_fields(tags)

    return (
        NormalizedOsmWay(
            osm_type=str(osm_type or "way").strip().lower()[:16],
            osm_id=int(osm_id),
            highway=hw_raw,
            network_layer=layer_name,
            road_name=road_name,
            road_ref=str(tags["ref"]).strip()[:64] if tags.get("ref") else None,
            surface=str(tags["surface"]).strip()[:64] if tags.get("surface") else None,
            smoothness=str(tags["smoothness"]).strip()[:64] if tags.get("smoothness") else None,
            width_m=_parse_optional_width_m(tags.get("width")),
            lanes=_parse_optional_int(tags.get("lanes")),
            maxspeed=str(tags["maxspeed"]).strip()[:32] if tags.get("maxspeed") else None,
            oneway=str(tags["oneway"]).strip()[:16] if tags.get("oneway") else None,
            access=str(tags["access"]).strip()[:64] if tags.get("access") else None,
            bridge=str(tags["bridge"]).strip()[:32] if tags.get("bridge") else None,
            tunnel=str(tags["tunnel"]).strip()[:32] if tags.get("tunnel") else None,
            layer=_parse_optional_int(tags.get("layer")),
            service_type=str(tags["service"]).strip()[:64] if tags.get("service") else None,
            raw_tags_json=preserved_json,
            edit_timestamp=edit_timestamp,
            osm_version=int(osm_version) if osm_version is not None else None,
            minor_version=int(minor_version) if minor_version is not None else None,
            search_metadata=search_meta,
        ),
        None,
    )
