"""Domain constants and configuration defaults for SRAMS National GIS."""

# Motorable road classifications imported into the primary road network layer
MOTORABLE_HIGHWAY_CLASSES = frozenset(
    {
        "motorway",
        "motorway_link",
        "trunk",
        "trunk_link",
        "primary",
        "primary_link",
        "secondary",
        "secondary_link",
        "tertiary",
        "tertiary_link",
        "unclassified",
        "residential",
        "living_street",
        "service",
        "road",
    }
)

# Configurable non-primary layers (never mixed into standard motorable road queries)
TRACK_HIGHWAY_CLASSES = frozenset({"track"})
PEDESTRIAN_HIGHWAY_CLASSES = frozenset({"footway", "pedestrian", "steps", "path"})
CYCLE_HIGHWAY_CLASSES = frozenset({"cycleway"})

EXCLUDED_HIGHWAY_STATUSES = frozenset(
    {"proposed", "abandoned", "construction", "disused", "razed", "planned"}
)

ALL_EXTRACTABLE_HIGHWAY_CLASSES = (
    MOTORABLE_HIGHWAY_CLASSES
    | TRACK_HIGHWAY_CLASSES
    | PEDESTRIAN_HIGHWAY_CLASSES
    | CYCLE_HIGHWAY_CLASSES
)

# Zoom-tiered road classes for fast MVT rendering
NATIONAL_ZOOM_MAX = 6
REGIONAL_ZOOM_MAX = 11

NATIONAL_HIGHWAY_CLASSES = frozenset(
    {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link"}
)

REGIONAL_ARTERIAL_CLASSES = NATIONAL_HIGHWAY_CLASSES | frozenset(
    {"secondary", "secondary_link"}
)

REGIONAL_HIGHWAY_CLASSES = REGIONAL_ARTERIAL_CLASSES | frozenset(
    {"tertiary", "tertiary_link"}
)

# Road physical condition codes (agreed 4-state system)
CONDITION_GREEN = "green"
CONDITION_YELLOW = "yellow"
CONDITION_RED = "red"
CONDITION_GREY = "grey"
VALID_CONDITIONS = frozenset({CONDITION_GREEN, CONDITION_YELLOW, CONDITION_RED, CONDITION_GREY})

ASSESSMENT_UNVERIFIED = "unverified"
ASSESSMENT_INSUFFICIENT = "insufficient_evidence"
ASSESSMENT_AI_ESTIMATED = "ai_estimated"
ASSESSMENT_VERIFIED = "verified"

VALID_ASSESSMENT_STATUSES = frozenset(
    {ASSESSMENT_UNVERIFIED, ASSESSMENT_INSUFFICIENT, ASSESSMENT_AI_ESTIMATED, ASSESSMENT_VERIFIED}
)

PRIORITY_UNASSESSED = "unassessed"
PRIORITY_LOW = "low"
PRIORITY_MEDIUM = "medium"
PRIORITY_HIGH = "high"
PRIORITY_CRITICAL = "critical"
VALID_PRIORITIES = frozenset(
    {PRIORITY_CRITICAL, PRIORITY_HIGH, PRIORITY_MEDIUM, PRIORITY_LOW, PRIORITY_UNASSESSED}
)
VALID_WORK_STATUSES = frozenset({"reported", "scheduled", "in_progress", "completed"})
VALID_ISSUE_TYPES = frozenset(
    {"pothole", "surface_crack", "waterlogging", "rutting", "shoulder_damage", "other"}
)

# Road importance weights (used only alongside verified damage/condition, never fabricated traffic)
ROAD_IMPORTANCE_WEIGHTS = {
    "motorway": 1.0,
    "motorway_link": 0.9,
    "trunk": 0.95,
    "trunk_link": 0.85,
    "primary": 0.85,
    "primary_link": 0.75,
    "secondary": 0.70,
    "secondary_link": 0.65,
    "tertiary": 0.55,
    "tertiary_link": 0.50,
    "unclassified": 0.40,
    "residential": 0.40,
    "living_street": 0.35,
    "service": 0.25,
    "road": 0.35,
    "track": 0.20,
}

# India geographic extent (WGS84 lon/lat)
INDIA_BBOX = (68.0, 6.5, 97.5, 37.5)
INDIA_CENTER = (22.3511, 78.6677)  # (lat, lon)
INDIA_INITIAL_ZOOM = 5

SEGMENTATION_METHOD_VERSION = "srams-seg-v1"
ASSESSMENT_ALGORITHM_VERSION = "srams-rhi-v2"
PRIVACY_PROCESSOR_VERSION = "opencv-haar-plate-v2"
AI_DAMAGE_MODEL_VERSION = "yolov8n-srams-v1"

# Experimental class-specific YOLOv8n confidence thresholds derived from exploratory
# test-set curves; recalibrate using validation data before final performance reporting.
DEFAULT_AI_CLASS_THRESHOLDS = {
    0: 0.357,  # pothole
    1: 0.475,  # alligator_cracking
    2: 0.285,  # lateral_cracking
    3: 0.293,  # longitudinal_cracking
}

# Multi-factor Road Health Index (RHI v2) explicit normalized weights
RHI_WEIGHTS = {
    "defect_severity": 0.48,       # Deducted for verified defects / high-confidence AI detections
    "evidence_density": 0.14,      # Unique issue clusters corroborating distress
    "surface_vulnerability": 0.12, # Unpaved/gravel/cobble vs asphalt/concrete surface resilience
    "road_importance": 0.16,       # Network hierarchy (motorway/primary > residential/service)
    "maintenance_mitigation": 0.10,# Penalty for overdue maintenance vs recovery credit on completed work
}


def classify_network_layer(highway: str) -> str:
    if highway in MOTORABLE_HIGHWAY_CLASSES:
        return "motorable"
    if highway in TRACK_HIGHWAY_CLASSES:
        return "track"
    if highway in CYCLE_HIGHWAY_CLASSES:
        return "cycle"
    if highway in PEDESTRIAN_HIGHWAY_CLASSES:
        return "pedestrian"
    return "other"
