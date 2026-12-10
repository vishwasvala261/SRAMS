"""Independent hosted-API OSM GeoParquet national road ingestion module."""

from .audit import capture_baseline, national_coverage_report, verify_preservation
from .checkpoints import IngestionCheckpointStore
from .deduplicator import (
    ExistingDbWaySnapshot,
    WayDeduplicator,
    load_existing_way_ids,
    load_existing_way_ids_for_subset,
)
from .extractor import OsmGridExtractor
from .geometry import decode_feature_geometry, segment_normalized_way
from .grid import GridCell, build_grid_for_bbox, build_india_grid
from .normalizer import HighwayPolicy, NormalizedOsmWay, coerce_tags_dict, normalize_osm_feature
from .promoter import StagingPromoter
from .provider import (
    AdaptiveSubdivideRequired,
    DEFAULT_OHSOME_V2_URL,
    MissingCredentialsError,
    OhsomeProviderClient,
    ProviderError,
    QuotaExceededError,
    RawOhsomeFeature,
    SlidingWindowRateLimiter,
    parse_ohsome_parquet_bytes,
)
from .staging import StagedIngestionBatch, StagedIngestionCell, StagedOsmWay, StagingStore

__all__ = [
    "AdaptiveSubdivideRequired",
    "DEFAULT_OHSOME_V2_URL",
    "ExistingDbWaySnapshot",
    "GridCell",
    "HighwayPolicy",
    "IngestionCheckpointStore",
    "MissingCredentialsError",
    "NormalizedOsmWay",
    "OhsomeProviderClient",
    "OsmGridExtractor",
    "ProviderError",
    "QuotaExceededError",
    "RawOhsomeFeature",
    "SlidingWindowRateLimiter",
    "StagedIngestionBatch",
    "StagedIngestionCell",
    "StagedOsmWay",
    "StagingPromoter",
    "StagingStore",
    "WayDeduplicator",
    "build_grid_for_bbox",
    "build_india_grid",
    "capture_baseline",
    "coerce_tags_dict",
    "decode_feature_geometry",
    "load_existing_way_ids",
    "load_existing_way_ids_for_subset",
    "national_coverage_report",
    "normalize_osm_feature",
    "parse_ohsome_parquet_bytes",
    "segment_normalized_way",
    "verify_preservation",
]
