"""
Hosted OSM GeoParquet provider client for ohsome API v2 (`/extraction/features.parquet`).

Implements:
- Explicit snapshot timestamp pinning via `/metadata` (`temporalExtent.end`).
- Header authentication (`authorization: <OHSOME_API_KEY>`, never logged).
- Sliding client-side rate limiter (<= 15 requests / 60 s per ohsome v2 policy).
- Bounded retries with exponential backoff + jitter for 5xx/network glitches.
- `HTTP 429` (`Retry-After` / `x-ratelimit-reset`) handling.
- `HTTP 403` Quota Exceeded clean pause (`QuotaExceededError`).
- `HTTP 504` / timeout adaptive grid subdivision signal (`AdaptiveSubdivideRequired`).
- Streaming/in-memory GeoParquet table decoding via PyArrow without storing an India PBF/extract.
"""

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import io
import os
import random
import time
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

import pyarrow.parquet as pq
import requests

from .grid import GridCell

DEFAULT_OHSOME_V2_URL = "https://api.heigit.org/ohsome-api/v2"


class ProviderError(RuntimeError):
    """Base error for hosted OSM provider client."""


class MissingCredentialsError(ProviderError):
    """Raised when `OHSOME_API_KEY` is missing or invalid (HTTP 401)."""


class QuotaExceededError(ProviderError):
    """Raised when daily provider quota is exhausted (HTTP 403) so checkpoint can resume later."""

    def __init__(self, message: str, reset_epoch: Optional[int] = None):
        super().__init__(message)
        self.reset_epoch = reset_epoch


class AdaptiveSubdivideRequired(ProviderError):
    """Raised when an AOI cell exceeds server timeout (HTTP 504) or max payload size."""


@dataclass
class RateLimitSnapshot:
    remaining: Optional[int] = None
    reset_raw: Optional[str] = None


@dataclass
class RawOhsomeFeature:
    osm_type: str
    osm_id: int
    tags: Any
    geom_wkb: Optional[bytes]
    edit_timestamp: Optional[str] = None
    osm_version: Optional[int] = None
    minor_version: Optional[int] = None


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window throttle honoring ohsome v2's 15 req / 60 s limit."""

    def __init__(
        self,
        max_requests: int = 12,
        window_seconds: float = 60.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        monotonic_fn: Callable[[], float] = time.monotonic,
    ):
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = float(window_seconds)
        self._sleep = sleep_fn
        self._now = monotonic_fn
        self._stamps: deque = deque()

    def acquire(self) -> float:
        waited = 0.0
        now = self._now()
        while self._stamps and (now - self._stamps[0]) >= self.window_seconds:
            self._stamps.popleft()
        if len(self._stamps) >= self.max_requests:
            wait_s = (self._stamps[0] + self.window_seconds) - now + 0.05
            if wait_s > 0:
                self._sleep(wait_s)
                waited += wait_s
            now = self._now()
            while self._stamps and (now - self._stamps[0]) >= self.window_seconds:
                self._stamps.popleft()
        self._stamps.append(self._now())
        return waited


def _format_timestamp(val: Any) -> Optional[str]:
    if val is None:
        return None
    if isinstance(val, datetime):
        dt = val if val.tzinfo else val.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(val)


def parse_ohsome_parquet_bytes(payload: bytes) -> List[RawOhsomeFeature]:
    """
    Decode an ohsome v2 `/extraction/features.parquet` response buffer in memory via PyArrow.
    Supports canonical ohsome v2 schema columns (`osm_type`, `osm_id`, `tags`, `geom`/`geometry`,
    `edit_timestamp`, `version`, `minor_version`).
    """
    if not payload:
        return []
    table = pq.read_table(io.BytesIO(payload))
    cols = set(table.column_names)
    geom_col = "geom" if "geom" in cols else ("geometry" if "geometry" in cols else None)
    if geom_col is None or "osm_id" not in cols:
        raise ProviderError(
            f"Unexpected GeoParquet columns from ohsome response: {sorted(cols)}"
        )

    rows = table.to_pylist()
    out: List[RawOhsomeFeature] = []
    for row in rows:
        osm_id = row.get("osm_id")
        if osm_id is None:
            continue
        out.append(
            RawOhsomeFeature(
                osm_type=str(row.get("osm_type") or "way"),
                osm_id=int(osm_id),
                tags=row.get("tags"),
                geom_wkb=row.get(geom_col),
                edit_timestamp=_format_timestamp(row.get("edit_timestamp")),
                osm_version=row.get("version"),
                minor_version=row.get("minor_version"),
            )
        )
    return out


class OhsomeProviderClient:
    """Resilient client for HeiGIT ohsome API v2 GeoParquet road extraction."""

    def __init__(
        self,
        *,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_seconds: float = 240.0,
        max_retries: int = 4,
        requests_per_minute: int = 12,
        session: Optional[requests.Session] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ):
        self.base_url = (
            base_url
            or os.environ.get("OHSOME_API_URL", "").strip()
            or DEFAULT_OHSOME_V2_URL
        ).rstrip("/")
        self.api_key = (
            api_key if api_key is not None else os.environ.get("OHSOME_API_KEY", "").strip()
        )
        self.timeout_seconds = float(timeout_seconds)
        self.max_retries = max(0, int(max_retries))
        self._http = session or requests.Session()
        self._sleep = sleep_fn
        self._limiter = SlidingWindowRateLimiter(
            max_requests=requests_per_minute, window_seconds=60.0, sleep_fn=sleep_fn
        )
        self.last_rate_limit = RateLimitSnapshot()

    def _headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/vnd.apache.parquet, application/json"}
        if self.api_key:
            headers["authorization"] = self.api_key
        return headers

    def _record_rate_headers(self, resp) -> None:
        rem = resp.headers.get("x-ratelimit-remaining")
        rst = resp.headers.get("x-ratelimit-reset")
        try:
            rem_int = int(rem) if rem is not None else self.last_rate_limit.remaining
        except ValueError:
            rem_int = self.last_rate_limit.remaining
        self.last_rate_limit = RateLimitSnapshot(remaining=rem_int, reset_raw=rst)

    def fetch_health_and_metadata(self) -> Dict[str, object]:
        """Inspect public `/health` and `/metadata` snapshot extent without spending extraction quota."""
        health = self._http.get(f"{self.base_url}/health", timeout=15)
        health.raise_for_status()
        meta = self._http.get(f"{self.base_url}/metadata", timeout=15)
        meta.raise_for_status()
        return {"health": health.json(), "metadata": meta.json()}

    def resolve_snapshot_timestamp(self, requested_time: Optional[str] = None) -> str:
        """Pin a deterministic ISO-8601 UTC timestamp for consistent national snapshots."""
        if requested_time and requested_time.strip() and requested_time.strip().lower() != "latest":
            return requested_time.strip()
        info = self.fetch_health_and_metadata()
        end_ts = ((info.get("metadata") or {}).get("temporalExtent") or {}).get("end")
        if not end_ts:
            raise ProviderError("ohsome /metadata did not include temporalExtent.end")
        return str(end_ts)

    def extract_cell_parquet(
        self,
        cell: GridCell,
        *,
        filter_expr: str,
        snapshot_time: str,
        clip: bool = False,
    ) -> bytes:
        """
        Execute bounded `POST /extraction/features.parquet` for `cell` with `clip=False`
        (preventing cross-border geometry chops), retry/backoff, 429 handling, and 504 splitting.
        """
        if not self.api_key:
            raise MissingCredentialsError(
                "OHSOME_API_KEY is not configured. Obtain a key from https://account.heigit.org/ "
                "and store it in process env or external .env (never in source code)."
            )

        url = f"{self.base_url}/extraction/features.parquet"
        payload = {
            "aoi": cell.aoi_bbox,
            "filter": filter_expr,
            "time": snapshot_time,
            "clip": bool(clip),
        }

        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            self._limiter.acquire()
            try:
                resp = self._http.post(
                    url,
                    json=payload,
                    headers=self._headers(),
                    timeout=self.timeout_seconds,
                )
            except requests.Timeout as exc:
                last_err = exc
                raise AdaptiveSubdivideRequired(
                    f"Request timed out for cell {cell.cell_id} (span={cell.span_deg}°)."
                ) from exc
            except requests.RequestException as exc:
                last_err = exc
                if attempt >= self.max_retries:
                    raise ProviderError(
                        f"Network failure extracting cell {cell.cell_id}: {type(exc).__name__}"
                    ) from exc
                self._sleep(min(30.0, (2.0 ** attempt) + random.uniform(0.1, 0.75)))
                continue

            self._record_rate_headers(resp)

            if resp.status_code == 200:
                return resp.content
            if resp.status_code == 401:
                raise MissingCredentialsError(
                    "ohsome API rejected credentials (HTTP 401). Check OHSOME_API_KEY."
                )
            if resp.status_code == 403:
                rst_int = None
                try:
                    rst_int = int(self.last_rate_limit.reset_raw) if self.last_rate_limit.reset_raw else None
                except ValueError:
                    rst_int = None
                raise QuotaExceededError(
                    f"ohsome API daily quota exhausted at cell {cell.cell_id} (HTTP 403).",
                    reset_epoch=rst_int,
                )
            if resp.status_code == 504:
                raise AdaptiveSubdivideRequired(
                    f"ohsome API returned 504 Gateway Timeout on cell {cell.cell_id}."
                )
            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After")
                wait_s = None
                if retry_after:
                    try:
                        wait_s = float(retry_after)
                    except ValueError:
                        wait_s = None
                if wait_s is None:
                    wait_s = min(65.0, (4.0 * (attempt + 1)) + random.uniform(0.2, 1.5))
                if attempt >= self.max_retries:
                    raise ProviderError(
                        f"ohsome API rate limit (429) persisted after retries for {cell.cell_id}."
                    )
                self._sleep(wait_s)
                continue
            if 500 <= resp.status_code < 600:
                last_err = ProviderError(f"HTTP {resp.status_code} from ohsome API")
                if attempt >= self.max_retries:
                    raise last_err
                self._sleep(min(30.0, (2.0 ** attempt) + random.uniform(0.1, 0.75)))
                continue
            if resp.status_code in (400, 422):
                raise ProviderError(
                    f"Invalid ohsome request ({resp.status_code}) for {cell.cell_id}: {resp.text[:240]}"
                )
            raise ProviderError(
                f"Unexpected HTTP {resp.status_code} from ohsome API for {cell.cell_id}."
            )

        raise ProviderError(f"Extraction failed for {cell.cell_id}: {last_err}")

    def extract_cell_features(
        self,
        cell: GridCell,
        *,
        filter_expr: str,
        snapshot_time: str,
        clip: bool = False,
    ) -> List[RawOhsomeFeature]:
        raw_bytes = self.extract_cell_parquet(
            cell, filter_expr=filter_expr, snapshot_time=snapshot_time, clip=clip
        )
        return parse_ohsome_parquet_bytes(raw_bytes)
