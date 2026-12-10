"""
Resumable grid-partitioned GeoParquet extractor orchestrating provider -> normalizer ->
geometry validation -> cross-cell deduplication -> isolated staging + checkpoints.
"""

from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import uuid
from typing import Callable, Deque, Dict, List, Optional, Sequence, Tuple

from .checkpoints import IngestionCheckpointStore
from .deduplicator import WayDeduplicator
from .geometry import decode_feature_geometry
from .grid import GridCell, build_india_grid
from .normalizer import HighwayPolicy, normalize_osm_feature
from .provider import (
    AdaptiveSubdivideRequired,
    OhsomeProviderClient,
    QuotaExceededError,
)
from .staging import StagingStore


class OsmGridExtractor:
    """Executes resumable bounded-cell extraction from hosted ohsome API v2 into `StagingStore`."""

    def __init__(
        self,
        *,
        provider: OhsomeProviderClient,
        staging: StagingStore,
        checkpoints: IngestionCheckpointStore,
        policy: Optional[HighwayPolicy] = None,
        min_cell_deg: float = 0.0625,
    ):
        self.provider = provider
        self.staging = staging
        self.checkpoints = checkpoints
        self.policy = policy or HighwayPolicy()
        self.min_cell_deg = float(min_cell_deg)

    def _process_single_cell(
        self,
        *,
        batch_key: str,
        cell: GridCell,
        filter_expr: str,
        snapshot_time: str,
        dedup: WayDeduplicator,
    ) -> Dict[str, object]:
        features = self.provider.extract_cell_features(
            cell,
            filter_expr=filter_expr,
            snapshot_time=snapshot_time,
            clip=False,
        )
        if not features:
            self.staging.record_cell_outcome(
                batch_key=batch_key,
                cell=cell,
                status="empty",
                extracted_rows=0,
            )
            return {
                "status": "empty",
                "extracted_rows": 0,
                "staged_ways": 0,
                "duplicate_ways": 0,
                "rejected_ways": 0,
                "lifecycle_skipped": 0,
            }

        stage_payloads: List[Dict[str, object]] = []
        dup_count = 0
        rejected_count = 0
        lifecycle_count = 0

        for feat in features:
            if not dedup.mark_if_new(feat.osm_type, feat.osm_id):
                dup_count += 1
                continue

            norm, norm_reason = normalize_osm_feature(
                osm_type=feat.osm_type,
                osm_id=feat.osm_id,
                raw_tags=feat.tags,
                edit_timestamp=feat.edit_timestamp,
                osm_version=feat.osm_version,
                minor_version=feat.minor_version,
                policy=self.policy,
            )
            if norm is None:
                if norm_reason and norm_reason.startswith("lifecycle"):
                    lifecycle_count += 1
                else:
                    rejected_count += 1
                continue

            geom, geom_reason = decode_feature_geometry(feat.geom_wkb)
            if geom is None:
                rejected_count += 1
                continue

            min_lon, min_lat, max_lon, max_lat = geom.bounds
            stage_payloads.append(
                {
                    "osm_type": norm.osm_type,
                    "osm_id": norm.osm_id,
                    "edit_timestamp": norm.edit_timestamp,
                    "osm_version": norm.osm_version,
                    "minor_version": norm.minor_version,
                    "highway": norm.highway,
                    "network_layer": norm.network_layer,
                    "validation_status": "valid",
                    "rejection_reason": None,
                    "wkt_geometry": geom.wkt,
                    "min_lon": float(min_lon),
                    "min_lat": float(min_lat),
                    "max_lon": float(max_lon),
                    "max_lat": float(max_lat),
                    "raw_tags_json": norm.raw_tags_json,
                }
            )

        inserted, db_dups = self.staging.stage_ways(batch_key, cell.cell_id, stage_payloads)
        dup_count += db_dups
        self.staging.record_cell_outcome(
            batch_key=batch_key,
            cell=cell,
            status="completed",
            extracted_rows=len(features),
            valid_ways=inserted,
            duplicate_ways=dup_count,
            rejected_ways=rejected_count,
            lifecycle_skipped=lifecycle_count,
        )
        return {
            "status": "completed",
            "extracted_rows": len(features),
            "staged_ways": inserted,
            "duplicate_ways": dup_count,
            "rejected_ways": rejected_count,
            "lifecycle_skipped": lifecycle_count,
        }

    def run_extraction(
        self,
        *,
        batch_key: str,
        cells: Sequence[GridCell],
        snapshot_time: Optional[str] = None,
        max_cells: Optional[int] = None,
        resume: bool = True,
        progress_cb: Optional[Callable[[str, Dict[str, object]], None]] = None,
    ) -> Dict[str, object]:
        t0 = time.monotonic()
        self.checkpoints.clear_pause(batch_key)
        filter_expr = self.policy.to_ohsome_filter()

        ckpt = self.checkpoints.load(batch_key) if resume else None
        if ckpt is None:
            resolved_time = self.provider.resolve_snapshot_timestamp(snapshot_time)
            ckpt = {
                "batch_key": batch_key,
                "import_batch_id": str(uuid.uuid4()),
                "provider": "ohsome_v2",
                "snapshot_timestamp": resolved_time,
                "highway_filter": filter_expr,
                "grid_step_deg": cells[0].span_deg if cells else 0.5,
                "status": "running",
                "cells": {c.cell_id: {**c.to_dict(), "status": "pending"} for c in cells},
                "totals": {
                    "extracted_rows": 0,
                    "staged_ways": 0,
                    "duplicate_ways": 0,
                    "rejected_ways": 0,
                    "lifecycle_skipped": 0,
                    "subdivided_cells": 0,
                },
                "quota_pause_info": None,
            }
        else:
            ckpt["status"] = "running"
            ckpt["quota_pause_info"] = None

        resolved_time = str(ckpt["snapshot_timestamp"])
        cell_map: Dict[str, Dict[str, object]] = ckpt["cells"]  # type: ignore[assignment]
        self.staging.upsert_batch(
            batch_key=batch_key,
            import_batch_id=str(ckpt["import_batch_id"]),
            provider="ohsome_v2",
            snapshot_timestamp=resolved_time,
            highway_filter=filter_expr,
            grid_step_deg=float(ckpt.get("grid_step_deg") or 0.5),
            status="running",
            total_cells=len(cell_map),
        )
        self.staging.seed_cells_if_missing(batch_key, cells)
        self.checkpoints.save(batch_key, ckpt)

        # Build queue of pending / previously failed cells cleanly in deterministic order
        queue: Deque[GridCell] = deque()
        for cid, meta in cell_map.items():
            if meta.get("status") in {"pending", "failed"}:
                queue.append(
                    GridCell(
                        cell_id=str(meta["cell_id"]),
                        min_lon=float(meta["min_lon"]),
                        min_lat=float(meta["min_lat"]),
                        max_lon=float(meta["max_lon"]),
                        max_lat=float(meta["max_lat"]),
                        depth=int(meta.get("depth", 0)),
                        parent_cell_id=meta.get("parent_cell_id"),
                        state_hint=meta.get("state_hint"),
                    )
                )

        dedup = WayDeduplicator()
        processed_this_run = 0
        run_status = "completed"

        while queue:
            if max_cells is not None and processed_this_run >= max_cells:
                run_status = "partial_limit"
                break
            if self.checkpoints.is_pause_requested(batch_key):
                run_status = "paused"
                break

            cell = queue.popleft()
            try:
                stats = self._process_single_cell(
                    batch_key=batch_key,
                    cell=cell,
                    filter_expr=filter_expr,
                    snapshot_time=resolved_time,
                    dedup=dedup,
                )
                cell_map[cell.cell_id] = {**cell.to_dict(), **stats}
                for key in ("extracted_rows", "staged_ways", "duplicate_ways", "rejected_ways", "lifecycle_skipped"):
                    ckpt["totals"][key] = int(ckpt["totals"].get(key, 0)) + int(stats.get(key, 0))
                processed_this_run += 1
                self.checkpoints.save(batch_key, ckpt)
                if progress_cb:
                    progress_cb(cell.cell_id, stats)

            except AdaptiveSubdivideRequired as exc:
                if cell.span_deg * 0.5 >= self.min_cell_deg - 1e-6:
                    children = cell.subdivide()
                    cell_map[cell.cell_id] = {
                        **cell.to_dict(),
                        "status": "subdivided",
                        "error": str(exc),
                    }
                    self.staging.record_cell_outcome(
                        batch_key=batch_key,
                        cell=cell,
                        status="subdivided",
                        last_error=str(exc),
                    )
                    self.staging.seed_cells_if_missing(batch_key, children)
                    for child in reversed(children):
                        cell_map[child.cell_id] = {**child.to_dict(), "status": "pending"}
                        queue.appendleft(child)
                    ckpt["totals"]["subdivided_cells"] = int(ckpt["totals"].get("subdivided_cells", 0)) + 1
                    self.checkpoints.save(batch_key, ckpt)
                else:
                    cell_map[cell.cell_id] = {**cell.to_dict(), "status": "failed", "error": str(exc)}
                    self.staging.record_cell_outcome(
                        batch_key=batch_key,
                        cell=cell,
                        status="failed",
                        last_error=str(exc),
                    )
                    processed_this_run += 1
                    self.checkpoints.save(batch_key, ckpt)

            except QuotaExceededError as exc:
                cell_map[cell.cell_id] = {**cell.to_dict(), "status": "pending", "error": str(exc)}
                ckpt["status"] = "quota_paused"
                ckpt["quota_pause_info"] = {"message": str(exc), "reset_epoch": exc.reset_epoch}
                run_status = "quota_paused"
                self.checkpoints.save(batch_key, ckpt)
                break

            except Exception as exc:
                cell_map[cell.cell_id] = {**cell.to_dict(), "status": "failed", "error": str(exc)}
                self.staging.record_cell_outcome(
                    batch_key=batch_key,
                    cell=cell,
                    status="failed",
                    last_error=str(exc),
                )
                processed_this_run += 1
                self.checkpoints.save(batch_key, ckpt)

        remaining_pending = sum(1 for m in cell_map.values() if m.get("status") == "pending")
        failed_count = sum(1 for m in cell_map.values() if m.get("status") == "failed")
        if run_status == "completed" and (remaining_pending > 0 or failed_count > 0):
            run_status = "completed_with_failures" if failed_count > 0 and remaining_pending == 0 else "partial"

        ckpt["status"] = run_status
        self.checkpoints.save(batch_key, ckpt)
        self.staging.upsert_batch(
            batch_key=batch_key,
            import_batch_id=str(ckpt["import_batch_id"]),
            provider="ohsome_v2",
            snapshot_timestamp=resolved_time,
            highway_filter=filter_expr,
            grid_step_deg=float(ckpt.get("grid_step_deg") or 0.5),
            status=run_status,
            total_cells=len(cell_map),
        )

        elapsed = round(time.monotonic() - t0, 2)
        summary = self.checkpoints.summarize(ckpt)
        summary["run_elapsed_seconds"] = elapsed
        summary["processed_cells_this_run"] = processed_this_run
        summary["estimated_remaining_seconds"] = self.checkpoints.estimate_eta_seconds(
            processed_cells=processed_this_run,
            remaining_cells=remaining_pending,
            elapsed_seconds=elapsed,
        )
        return summary
