"""
Atomic, resumable per-batch and per-cell JSON checkpointing with ETA and pause support.
"""

from datetime import datetime, timezone
import json
import os
import threading
import time
from typing import Dict, List, Optional


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class IngestionCheckpointStore:
    """Persists resumable extraction/promotion state cleanly on disk using atomic file swap."""

    def __init__(self, work_dir: str):
        self.work_dir = os.path.abspath(work_dir)
        self.ckpt_dir = os.path.join(self.work_dir, "osm_ingestion_checkpoints")
        os.makedirs(self.ckpt_dir, exist_ok=True)
        self._lock = threading.Lock()

    def _safe_key(self, batch_key: str) -> str:
        return "".join(c if c.isalnum() or c in "-_" else "_" for c in batch_key)

    def path_for(self, batch_key: str) -> str:
        return os.path.join(self.ckpt_dir, f"{self._safe_key(batch_key)}.json")

    def cancel_flag_path(self, batch_key: str) -> str:
        return os.path.join(self.ckpt_dir, f"{self._safe_key(batch_key)}.pause")

    def request_pause(self, batch_key: str, reason: str = "operator_requested") -> str:
        flag = self.cancel_flag_path(batch_key)
        with open(flag, "w", encoding="utf-8") as fh:
            json.dump({"requested_at": _utc_iso(), "reason": reason}, fh)
        return flag

    def clear_pause(self, batch_key: str) -> None:
        flag = self.cancel_flag_path(batch_key)
        if os.path.isfile(flag):
            os.remove(flag)

    def is_pause_requested(self, batch_key: str) -> bool:
        return os.path.isfile(self.cancel_flag_path(batch_key))

    def load(self, batch_key: str) -> Optional[Dict[str, object]]:
        p = self.path_for(batch_key)
        if not os.path.isfile(p):
            return None
        with open(p, "r", encoding="utf-8") as fh:
            return json.load(fh)

    def save(self, batch_key: str, payload: Dict[str, object]) -> str:
        p = self.path_for(batch_key)
        tmp = f"{p}.tmp.{os.getpid()}"
        payload["updated_at"] = _utc_iso()
        with self._lock:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
            os.replace(tmp, p)
        return p

    @staticmethod
    def estimate_eta_seconds(
        *,
        processed_cells: int,
        remaining_cells: int,
        elapsed_seconds: float,
    ) -> Optional[float]:
        if processed_cells <= 0 or elapsed_seconds <= 0:
            return None
        rate = processed_cells / elapsed_seconds
        if rate <= 0:
            return None
        return round(remaining_cells / rate, 1)

    @staticmethod
    def summarize(ckpt: Optional[Dict[str, object]]) -> Dict[str, object]:
        if not ckpt:
            return {"exists": False}
        cells = ckpt.get("cells") or {}
        by_status: Dict[str, int] = {}
        for item in cells.values():
            st = str(item.get("status", "unknown"))
            by_status[st] = by_status.get(st, 0) + 1
        return {
            "exists": True,
            "batch_key": ckpt.get("batch_key"),
            "import_batch_id": ckpt.get("import_batch_id"),
            "snapshot_timestamp": ckpt.get("snapshot_timestamp"),
            "status": ckpt.get("status"),
            "total_cells": len(cells),
            "by_status": by_status,
            "totals": ckpt.get("totals", {}),
            "quota_pause_info": ckpt.get("quota_pause_info"),
            "updated_at": ckpt.get("updated_at"),
        }
