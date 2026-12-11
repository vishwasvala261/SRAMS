"""
Resumable, streaming, disk-backed pan-India OpenStreetMap importer.

Pipeline stages:
1. Verify system capacity (disk free space, RAM, DB connection) and PBF checksum.
2. Pass 1: Stream PBF ways & boundary relations to disk shards on `D:` without
   building an in-memory national graph; build sorted unique `needed_nodes.npy`
   and global topological `node_degrees.npy`.
3. Pass 2: Stream PBF `Node`/`DenseNodes` blocks into disk-backed `node_coords.dat`
   (`int32` `[N, 2]` `(lon_e7, lat_e7)`) via `np.searchsorted`.
4. Boundaries: Reassemble `admin_regions`, build containment hierarchy, match verified LGD codes,
   and upsert idempotently into `admin_regions`.
5. Partitioning: Route extracted road ways with resolved coordinates into `2° x 2°` spatial
   partition files on `D:`.
6. Partitioned Import + Capacity Check: Segment each partition in local metric UTM CRS, assign
   spatial `admin_regions`, reconcile/upsert into `road_segments` + `road_segment_sources` in
   manageable transactions, checkpoint progress after every partition, and support safe resumption.
"""

import ctypes
import hashlib
import json
import logging
import math
import os
import shutil
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np
import requests
from shapely import STRtree, make_valid, prepare as shapely_prepare, wkt as shapely_wkt
from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import linemerge
from sqlalchemy import func, inspect as sa_inspect, select, text

from ..database import Database
from ..models.gis import (
    AdminRegion,
    GisImportBatch,
    GisSourceMapping,
    RoadCorridor,
    RoadSegment,
    RoadSegmentRelationship,
    RoadSegmentSource,
    RoadWayMetadata,
    generate_road_code,
)
from .search_normalizer import build_way_metadata_fields
from .boundaries import (
    AssembledAdminRegion,
    assemble_boundary_relation,
    build_containment_hierarchy,
    match_verified_lgd_codes,
    normalize_region_key,
)
from .constants import (
    ALL_EXTRACTABLE_HIGHWAY_CLASSES,
    EXCLUDED_HIGHWAY_STATUSES,
    MOTORABLE_HIGHWAY_CLASSES,
)
from .pbf_reader import (
    OsmRelationRecord,
    OsmWayRecord,
    iter_node_coordinate_batches,
    iter_relations,
    iter_ways,
    read_pbf_header,
)
from .regions import VerifiedTargetRegion, resolve_target_region
from .segmentation import (
    ClippedRoadPart,
    ExtractedRoadWay,
    SegmentedRoadRecord,
    clip_way_to_boundary,
    segment_clipped_road_network,
    segment_road_network,
)

logger = logging.getLogger("srams.gis.importer")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def check_system_capacity(target_dir: str) -> Dict[str, object]:
    """Return actual disk free bytes on `target_dir` and system physical memory stats."""
    os.makedirs(target_dir, exist_ok=True)
    disk = shutil.disk_usage(target_dir)

    ram_total_bytes = 0
    ram_free_bytes = 0
    if os.name == "nt":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            ram_total_bytes = int(mem.ullTotalPhys)
            ram_free_bytes = int(mem.ullAvailPhys)
    else:
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as fh:
                info = {}
                for line in fh:
                    k, v = line.split(":", 1)
                    info[k.strip()] = int(v.strip().split()[0]) * 1024
                ram_total_bytes = info.get("MemTotal", 0)
                ram_free_bytes = info.get("MemAvailable", info.get("MemFree", 0))
        except OSError:
            pass

    return {
        "target_dir": os.path.abspath(target_dir),
        "disk_total_gb": round(disk.total / (1024**3), 2),
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "disk_free_bytes": int(disk.free),
        "ram_total_gb": round(ram_total_bytes / (1024**3), 2),
        "ram_free_gb": round(ram_free_bytes / (1024**3), 2),
        "ram_free_bytes": int(ram_free_bytes),
    }


def compute_file_checksums(file_path: str) -> Dict[str, object]:
    """Stream MD5 and SHA-256 checksums + byte size without loading file in RAM."""
    md5 = hashlib.md5()
    sha256 = hashlib.sha256()
    size = 0
    with open(file_path, "rb") as fh:
        while True:
            chunk = fh.read(8 * 1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            md5.update(chunk)
            sha256.update(chunk)
    return {
        "file_size_bytes": size,
        "md5": md5.hexdigest(),
        "sha256": sha256.hexdigest(),
    }


def verify_pbf_md5(pbf_path: str, md5_sidecar_path: Optional[str] = None) -> Dict[str, object]:
    """Verify PBF against a `.md5` sidecar file if present."""
    sums = compute_file_checksums(pbf_path)
    sidecar = md5_sidecar_path or f"{pbf_path}.md5"
    expected_md5 = None
    verified = None
    if os.path.isfile(sidecar):
        with open(sidecar, "r", encoding="utf-8") as fh:
            first = fh.readline().strip().split()
            if first:
                expected_md5 = first[0].lower()
                verified = expected_md5 == sums["md5"]
    return {**sums, "expected_md5": expected_md5, "md5_verified": verified}


def download_india_pbf(
    dest_path: str,
    url: str = "https://download.geofabrik.de/asia/india/india-latest.osm.pbf",
    min_free_gb: float = 10.0,
) -> Dict[str, object]:
    """Download `india-latest.osm.pbf` + `.md5` sidecar only when absent or invalid."""
    dest_dir = os.path.dirname(os.path.abspath(dest_path))
    cap = check_system_capacity(dest_dir)
    if cap["disk_free_gb"] < min_free_gb:
        raise RuntimeError(
            f"Insufficient free disk space in {dest_dir}: {cap['disk_free_gb']} GiB < {min_free_gb} GiB"
        )

    md5_url = f"{url}.md5"
    md5_path = f"{dest_path}.md5"
    resp_md5 = requests.get(md5_url, timeout=30)
    resp_md5.raise_for_status()
    with open(md5_path, "wb") as fh:
        fh.write(resp_md5.content)

    if os.path.isfile(dest_path):
        check = verify_pbf_md5(dest_path, md5_path)
        if check["md5_verified"]:
            return {"status": "already_present_verified", "path": dest_path, **check}

    tmp_path = f"{dest_path}.part"
    with requests.get(url, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        with open(tmp_path, "wb") as fh:
            for chunk in resp.iter_content(chunk_size=4 * 1024 * 1024):
                if chunk:
                    fh.write(chunk)
    os.replace(tmp_path, dest_path)

    check = verify_pbf_md5(dest_path, md5_path)
    if check["md5_verified"] is False:
        raise RuntimeError(
            f"Checksum mismatch for {dest_path}: got {check['md5']}, expected {check['expected_md5']}"
        )
    return {"status": "downloaded_verified", "path": dest_path, **check}


class NationalOsmImporter:
    """
    Streaming, partitioned, checkpoint-resumable importer for OpenStreetMap PBF files.
    """

    def __init__(
        self,
        database: Database,
        work_dir: str,
        directory_service=None,
        max_segment_length_m: float = 100.0,
        partition_deg: float = 1.0,
        db_batch_size: int = 1000,
        include_non_motorable: bool = False,
    ):
        self.db = database
        self.work_dir = os.path.abspath(work_dir)
        self.directory_service = directory_service
        self.max_segment_length_m = max_segment_length_m
        self.partition_deg = partition_deg
        self.db_batch_size = db_batch_size
        self.include_non_motorable = include_non_motorable

        self.cache_dir = os.path.join(self.work_dir, "cache")
        self.parts_dir = os.path.join(self.work_dir, "partitions")
        self.ckpt_dir = os.path.join(self.work_dir, "checkpoints")
        for d in (self.work_dir, self.cache_dir, self.parts_dir, self.ckpt_dir):
            os.makedirs(d, exist_ok=True)

    # ------------------------------------------------------------------ checkpointing
    def _checkpoint_path(self, batch_key: str) -> str:
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in batch_key)
        return os.path.join(self.ckpt_dir, f"{safe}.json")

    def _load_checkpoint(self, batch_key: str) -> Dict[str, object]:
        path = self._checkpoint_path(batch_key)
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        return {
            "stage": "init",
            "completed_partitions": [],
            "failed_partitions": {},
            "partition_stats": {},
        }

    def _save_checkpoint(self, batch_key: str, state: Dict[str, object]) -> None:
        path = self._checkpoint_path(batch_key)
        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=2, sort_keys=True)
        for attempt in range(5):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.03 * (attempt + 1))

    # ------------------------------------------------------------------ PBF stage 1 & 2
    def _prepare_pbf_work_files(
        self, pbf_path: str, batch_key: str, ckpt: Dict[str, object]
    ) -> Dict[str, object]:
        """
        Execute Pass 1 (ways + boundary relations -> disk + unique sorted needed node IDs)
        and Pass 2 (node coordinates -> disk memmap), skipping cleanly if checkpointed.
        """
        ways_file = os.path.join(self.cache_dir, f"{batch_key}_ways.jsonl")
        rels_file = os.path.join(self.cache_dir, f"{batch_key}_rels.jsonl")
        bways_file = os.path.join(self.cache_dir, f"{batch_key}_bways.jsonl")
        nodes_npy = os.path.join(self.cache_dir, f"{batch_key}_needed_nodes.npy")
        degrees_npy = os.path.join(self.cache_dir, f"{batch_key}_node_degrees.npy")
        coords_dat = os.path.join(self.cache_dir, f"{batch_key}_node_coords.dat")

        allowed_classes = (
            ALL_EXTRACTABLE_HIGHWAY_CLASSES
            if self.include_non_motorable
            else MOTORABLE_HIGHWAY_CLASSES
        )

        if ckpt.get("stage") in {"init"}:
            logger.info("Pass 1A: Streaming administrative boundary relations from %s", pbf_path)
            boundary_relations: List[OsmRelationRecord] = []
            boundary_way_ids: Set[int] = set()
            for rel in iter_relations(pbf_path):
                if rel.tags.get("boundary") == "administrative" and str(
                    rel.tags.get("admin_level", "")
                ).strip() in {"2", "4", "5", "6", "7", "8"}:
                    boundary_relations.append(rel)
                    for m in rel.members:
                        if m.member_type == "way":
                            boundary_way_ids.add(m.ref_id)

            with open(rels_file, "w", encoding="utf-8") as rfh:
                for rel in boundary_relations:
                    rfh.write(
                        json.dumps(
                            {
                                "id": rel.osm_relation_id,
                                "t": rel.tags,
                                "m": [
                                    {"t": m.member_type, "r": m.ref_id, "role": m.role}
                                    for m in rel.members
                                ],
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )

            logger.info("Pass 1B: Streaming road ways and boundary member ways from %s", pbf_path)
            node_chunks: List[np.ndarray] = []
            node_buf: List[int] = []
            road_ways_count = 0

            def _flush_node_buf():
                if node_buf:
                    node_chunks.append(np.unique(np.asarray(node_buf, dtype=np.int64)))
                    node_buf.clear()
                    if len(node_chunks) >= 5:
                        merged = np.unique(np.concatenate(node_chunks))
                        node_chunks.clear()
                        node_chunks.append(merged)

            with (
                open(ways_file, "w", encoding="utf-8") as wfh,
                open(bways_file, "w", encoding="utf-8") as bfh,
            ):
                for way in iter_ways(pbf_path):
                    is_bway = way.osm_way_id in boundary_way_ids
                    hw = way.tags.get("highway", "").strip()
                    is_road = (
                        hw in allowed_classes
                        and hw not in EXCLUDED_HIGHWAY_STATUSES
                        and len(way.node_ids) >= 2
                    )
                    if is_bway:
                        bfh.write(
                            json.dumps(
                                {"id": way.osm_way_id, "n": way.node_ids},
                                separators=(",", ":"),
                            )
                            + "\n"
                        )
                    if is_road:
                        road_ways_count += 1
                        if road_ways_count % 1_000_000 == 0:
                            logger.info("Pass 1B progress: %d road ways extracted...", road_ways_count)
                        wfh.write(
                            json.dumps(
                                {
                                    "id": way.osm_way_id,
                                    "n": way.node_ids,
                                    "t": way.tags,
                                },
                                separators=(",", ":"),
                            )
                            + "\n"
                        )
                    if is_bway or is_road:
                        node_buf.extend(way.node_ids)
                        if len(node_buf) >= 2_000_000:
                            _flush_node_buf()

            _flush_node_buf()
            if node_chunks:
                needed_nodes = np.unique(np.concatenate(node_chunks))
            else:
                needed_nodes = np.empty((0,), dtype=np.int64)
            node_chunks.clear()
            np.save(nodes_npy, needed_nodes)

            # Global topological node degree count across all extracted road ways
            degrees = np.zeros((len(needed_nodes),), dtype=np.uint16)
            if len(needed_nodes) > 0:
                deg_buf: List[int] = []
                with open(ways_file, "r", encoding="utf-8") as wfh:
                    for line in wfh:
                        row = json.loads(line)
                        nids = row["n"]
                        deg_buf.extend(set(nids))
                        if len(nids) > 2 and nids[0] == nids[-1]:
                            deg_buf.append(nids[0])
                        if len(deg_buf) >= 1_000_000:
                            arr = np.asarray(deg_buf, dtype=np.int64)
                            idx = np.searchsorted(needed_nodes, arr)
                            valid = (idx < len(needed_nodes)) & (needed_nodes[np.minimum(idx, len(needed_nodes) - 1)] == arr)
                            np.add.at(degrees, idx[valid], 1)
                            deg_buf.clear()
                if deg_buf:
                    arr = np.asarray(deg_buf, dtype=np.int64)
                    idx = np.searchsorted(needed_nodes, arr)
                    valid = (idx < len(needed_nodes)) & (needed_nodes[np.minimum(idx, len(needed_nodes) - 1)] == arr)
                    np.add.at(degrees, idx[valid], 1)
            np.save(degrees_npy, degrees)

            ckpt["stage"] = "pass1_done"
            ckpt["road_ways_count"] = road_ways_count
            ckpt["boundary_relations_count"] = len(boundary_relations)
            ckpt["unique_needed_nodes"] = int(len(needed_nodes))
            self._save_checkpoint(batch_key, ckpt)
        else:
            needed_nodes = np.load(nodes_npy, mmap_mode="r")

        n_nodes = len(needed_nodes)
        if ckpt.get("stage") == "pass1_done":
            logger.info("Pass 2: Resolving %d referenced node coordinates on disk", n_nodes)
            if n_nodes > 0:
                coords_mm = np.memmap(coords_dat, dtype=np.int32, mode="w+", shape=(n_nodes, 2))
                coords_mm.fill(np.iinfo(np.int32).min)  # sentinel for missing node
                scanned_nodes = 0
                for batch_ids, lon_e7, lat_e7 in iter_node_coordinate_batches(pbf_path):
                    scanned_nodes += len(batch_ids)
                    if scanned_nodes % 25_000_000 < len(batch_ids):
                        logger.info("Pass 2 progress: %d nodes scanned...", scanned_nodes)
                    pos = np.searchsorted(needed_nodes, batch_ids)
                    clipped = np.minimum(pos, n_nodes - 1)
                    mask = (pos < n_nodes) & (needed_nodes[clipped] == batch_ids)
                    if np.any(mask):
                        matched_idx = pos[mask]
                        coords_mm[matched_idx, 0] = lon_e7[mask]
                        coords_mm[matched_idx, 1] = lat_e7[mask]
                coords_mm.flush()
                del coords_mm
            else:
                open(coords_dat, "wb").close()

            ckpt["stage"] = "pass2_done"
            self._save_checkpoint(batch_key, ckpt)

        return {
            "ways_file": ways_file,
            "rels_file": rels_file,
            "bways_file": bways_file,
            "nodes_npy": nodes_npy,
            "degrees_npy": degrees_npy,
            "coords_dat": coords_dat,
            "n_nodes": n_nodes,
        }

    @staticmethod
    def _lookup_coords(
        node_ids: Sequence[int], needed_nodes: np.ndarray, coords_mm: np.ndarray
    ) -> Optional[List[Tuple[float, float]]]:
        n_nodes = len(needed_nodes)
        if n_nodes == 0:
            return None
        arr = np.asarray(node_ids, dtype=np.int64)
        pos = np.searchsorted(needed_nodes, arr)
        if np.any(pos >= n_nodes):
            return None
        if not np.all(needed_nodes[pos] == arr):
            return None
        xy = coords_mm[pos]
        sentinel = np.iinfo(np.int32).min
        if np.any(xy[:, 0] == sentinel) or np.any(xy[:, 1] == sentinel):
            return None
        return [(float(x) * 1e-7, float(y) * 1e-7) for x, y in xy]

    # ------------------------------------------------------------------ Boundaries
    def _import_boundaries(
        self, files: Dict[str, object], batch_id: str
    ) -> Dict[str, object]:
        needed_nodes = np.load(files["nodes_npy"], mmap_mode="r")
        n_nodes = int(files["n_nodes"])
        coords_mm = (
            np.memmap(files["coords_dat"], dtype=np.int32, mode="r", shape=(n_nodes, 2))
            if n_nodes > 0
            else np.empty((0, 2), dtype=np.int32)
        )

        way_coords_lookup: Dict[int, List[Tuple[float, float]]] = {}
        with open(files["bways_file"], "r", encoding="utf-8") as bfh:
            for line in bfh:
                row = json.loads(line)
                coords = self._lookup_coords(row["n"], needed_nodes, coords_mm)
                if coords:
                    way_coords_lookup[int(row["id"])] = coords

        assembled: List[AssembledAdminRegion] = []
        geoms_by_rel_id: Dict[int, object] = {}
        skipped: Dict[str, int] = defaultdict(int)

        with open(files["rels_file"], "r", encoding="utf-8") as rfh:
            for line in rfh:
                raw = json.loads(line)
                rel = OsmRelationRecord(
                    osm_relation_id=int(raw["id"]),
                    tags=raw["t"],
                    members=[
                        type("M", (), {"member_type": m["t"], "ref_id": int(m["r"]), "role": m["role"]})()
                        for m in raw["m"]
                    ],
                )
                reg, err = assemble_boundary_relation(rel, way_coords_lookup, india_only=True)
                if err or reg is None:
                    skipped[err or "unknown"] += 1
                    continue
                assembled.append(reg)
                geoms_by_rel_id[reg.osm_relation_id] = shapely_wkt.loads(reg.wkt_geometry)

        assembled, pruned_outside_india = build_containment_hierarchy(
            assembled, geoms_by_rel_id, prune_outside_india=True
        )
        if pruned_outside_india:
            skipped["outside_india_hierarchy"] += pruned_outside_india
        match_verified_lgd_codes(assembled, self.directory_service)

        # Upsert into admin_regions (parents before children by admin_level)
        assembled.sort(key=lambda r: r.admin_level)
        inserted, updated = 0, 0
        rel_to_uuid: Dict[int, str] = {}

        with self.db.session() as session:
            with session.begin():
                existing_rows = session.execute(
                    select(AdminRegion.osm_relation_id, AdminRegion.region_id)
                ).all()
                for osm_id, reg_id in existing_rows:
                    if osm_id is not None:
                        rel_to_uuid[int(osm_id)] = reg_id

                for reg in assembled:
                    parent_uuid = (
                        rel_to_uuid.get(reg.parent_osm_relation_id)
                        if reg.parent_osm_relation_id
                        else None
                    )
                    existing_uuid = rel_to_uuid.get(reg.osm_relation_id)
                    if existing_uuid:
                        obj = session.get(AdminRegion, existing_uuid)
                        if obj:
                            obj.name = reg.name
                            obj.name_key = reg.name_key
                            obj.region_type = reg.region_type
                            obj.admin_level = reg.admin_level
                            obj.parent_region_id = parent_uuid
                            obj.geometry = reg.wkt_geometry
                            obj.min_lon = reg.min_lon
                            obj.min_lat = reg.min_lat
                            obj.max_lon = reg.max_lon
                            obj.max_lat = reg.max_lat
                            obj.import_batch_id = batch_id
                            if reg.lgd_code:
                                obj.lgd_code = reg.lgd_code
                                obj.lgd_match_status = reg.lgd_match_status
                                obj.verification_status = reg.verification_status
                            updated += 1
                            continue

                    new_uuid = str(uuid.uuid4())
                    rel_to_uuid[reg.osm_relation_id] = new_uuid
                    session.add(
                        AdminRegion(
                            region_id=new_uuid,
                            name=reg.name,
                            name_key=reg.name_key,
                            region_type=reg.region_type,
                            admin_level=reg.admin_level,
                            parent_region_id=parent_uuid,
                            country_code="IN",
                            osm_relation_id=reg.osm_relation_id,
                            lgd_code=reg.lgd_code,
                            lgd_match_status=reg.lgd_match_status,
                            geometry=reg.wkt_geometry,
                            min_lon=reg.min_lon,
                            min_lat=reg.min_lat,
                            max_lon=reg.max_lon,
                            max_lat=reg.max_lat,
                            source="OpenStreetMap",
                            verification_status=reg.verification_status,
                            import_batch_id=batch_id,
                        )
                    )
                    inserted += 1

        if n_nodes > 0:
            del coords_mm

        return {
            "inserted_regions": inserted,
            "updated_regions": updated,
            "skipped_reasons": dict(skipped),
            "by_type": {
                rt: sum(1 for r in assembled if r.region_type == rt)
                for rt in sorted({r.region_type for r in assembled})
            },
        }

    # ------------------------------------------------------------------ Partitioning
    def _build_spatial_partitions(
        self, files: Dict[str, object], batch_key: str, ckpt: Dict[str, object]
    ) -> List[str]:
        """Group road ways with resolved coords into spatial grid files on `D:`."""
        part_manifest_path = os.path.join(self.parts_dir, f"{batch_key}_manifest.json")
        if ckpt.get("stage") in {"partitions_ready", "importing", "completed"} and os.path.isfile(
            part_manifest_path
        ):
            with open(part_manifest_path, "r", encoding="utf-8") as fh:
                return json.load(fh)

        needed_nodes = np.load(files["nodes_npy"], mmap_mode="r")
        degrees = np.load(files["degrees_npy"], mmap_mode="r")
        n_nodes = int(files["n_nodes"])
        coords_mm = (
            np.memmap(files["coords_dat"], dtype=np.int32, mode="r", shape=(n_nodes, 2))
            if n_nodes > 0
            else np.empty((0, 2), dtype=np.int32)
        )

        # Keep open handles bounded (flush & reopen in chunks if many partitions)
        buffers: Dict[str, List[str]] = defaultdict(list)
        partition_keys: Set[str] = set()
        step = self.partition_deg
        incomplete_ways = 0

        def flush_partition(pkey: str) -> None:
            lines = buffers.pop(pkey, [])
            if not lines:
                return
            ppath = os.path.join(self.parts_dir, f"{batch_key}__{pkey}.jsonl")
            with open(ppath, "a", encoding="utf-8") as pfh:
                pfh.writelines(lines)

        # Clear any partial leftover files for clean rebuild of partitions stage
        for fname in os.listdir(self.parts_dir):
            if fname.startswith(f"{batch_key}__") and fname.endswith(".jsonl"):
                os.remove(os.path.join(self.parts_dir, fname))

        with open(files["ways_file"], "r", encoding="utf-8") as wfh:
            for line in wfh:
                row = json.loads(line)
                nids = row["n"]
                coords = self._lookup_coords(nids, needed_nodes, coords_mm)
                if not coords:
                    incomplete_ways += 1
                    continue

                # Determine junction nodes inside this way using global degree >= 2
                arr = np.asarray(nids, dtype=np.int64)
                pos = np.searchsorted(needed_nodes, arr)
                junc_nids = [
                    int(nid)
                    for nid, deg in zip(nids, degrees[pos])
                    if int(deg) >= 2
                ]

                lon0, lat0 = coords[0]
                lat_bin = int(lat0 // step * step)
                lon_bin = int(lon0 // step * step)
                pkey = f"lat{lat_bin}_lon{lon_bin}"
                partition_keys.add(pkey)

                buffers[pkey].append(
                    json.dumps(
                        {
                            "id": row["id"],
                            "n": nids,
                            "c": coords,
                            "j": junc_nids,
                            "t": row["t"],
                        },
                        separators=(",", ":"),
                    )
                    + "\n"
                )
                if len(buffers[pkey]) >= 5000:
                    flush_partition(pkey)

        for pkey in list(buffers.keys()):
            flush_partition(pkey)

        if n_nodes > 0:
            del coords_mm

        sorted_keys = sorted(partition_keys)
        with open(part_manifest_path, "w", encoding="utf-8") as fh:
            json.dump(sorted_keys, fh, indent=2)

        ckpt["stage"] = "partitions_ready"
        ckpt["incomplete_ways"] = incomplete_ways
        ckpt["total_partitions"] = len(sorted_keys)
        self._save_checkpoint(batch_key, ckpt)
        return sorted_keys

    # ------------------------------------------------------------------ Region index
    def _load_region_spatial_index(self):
        with self.db.session() as session:
            rows = session.execute(
                select(
                    AdminRegion.region_id,
                    AdminRegion.region_type,
                    AdminRegion.parent_region_id,
                    AdminRegion.geometry,
                )
            ).all()

        if not rows:
            return None, []

        geoms = []
        meta = []
        for reg_id, rtype, parent_id, wkt_str in rows:
            try:
                g = shapely_wkt.loads(wkt_str)
                shapely_prepare(g)
            except Exception:
                continue
            geoms.append(g)
            meta.append({"region_id": reg_id, "region_type": rtype, "parent_region_id": parent_id})

        if not geoms:
            return None, []
        return STRtree(geoms), meta

    @staticmethod
    def _resolve_segment_regions(
        rec: SegmentedRoadRecord,
        tree: Optional[STRtree],
        meta: List[Dict[str, Optional[str]]],
        default_regions: Optional[Dict[str, Optional[str]]] = None,
    ) -> Dict[str, Optional[str]]:
        defaults = default_regions or {}
        result = {
            "country_region_id": defaults.get("country_region_id"),
            "state_region_id": defaults.get("state_region_id"),
            "district_region_id": defaults.get("district_region_id"),
            "subdistrict_region_id": defaults.get("subdistrict_region_id"),
            "municipality_region_id": defaults.get("municipality_region_id"),
        }
        if tree is None:
            return result
        try:
            mid_lon = (rec.min_lon + rec.max_lon) * 0.5
            mid_lat = (rec.min_lat + rec.max_lat) * 0.5
            indices = tree.query(Point(mid_lon, mid_lat), predicate="intersects")
        except Exception:
            return result

        for idx in indices:
            m = meta[int(idx)]
            rtype = m["region_type"]
            if rtype == "country":
                result["country_region_id"] = m["region_id"]
            elif rtype in {"state", "union_territory"}:
                result["state_region_id"] = m["region_id"]
            elif rtype == "district":
                result["district_region_id"] = m["region_id"]
            elif rtype == "subdistrict":
                result["subdistrict_region_id"] = m["region_id"]
            elif rtype == "municipality":
                result["municipality_region_id"] = m["region_id"]
        return result

    # ------------------------------------------------------------------ Partition DB Upsert
    @staticmethod
    def _extract_way_corridor_meta(
        osm_way_id: int,
        coords: Sequence[Tuple[float, float]],
        tags: Dict[str, str],
    ) -> Optional[Dict[str, object]]:
        if len(coords) < 2:
            return None
        geom = LineString(coords)
        if geom.is_empty:
            return None
        min_lon, min_lat, max_lon, max_lat = geom.bounds
        road_name = (
            tags.get("name")
            or tags.get("name:en")
            or tags.get("alt_name")
            or tags.get("official_name")
            or None
        )
        road_name = str(road_name).strip()[:255] if road_name else None
        road_name_mr = str(tags["name:mr"]).strip()[:255] if tags.get("name:mr") else None
        road_name_gu = str(tags["name:gu"]).strip()[:255] if tags.get("name:gu") else None
        road_type = str(tags["highway"]).strip()[:64] if tags.get("highway") else None
        return {
            "osm_way_id": int(osm_way_id),
            "geometry": geom.wkt,
            "min_lon": float(min_lon),
            "min_lat": float(min_lat),
            "max_lon": float(max_lon),
            "max_lat": float(max_lat),
            "road_name": road_name,
            "road_name_mr": road_name_mr,
            "road_name_gu": road_name_gu,
            "road_type": road_type,
        }

    def _upsert_parent_corridors(
        self,
        session,
        chunk: List[SegmentedRoadRecord],
        chunk_regions: Sequence[Dict[str, Optional[str]]],
        way_geometries: Optional[Dict[int, Dict[str, object]]] = None,
    ) -> Dict[int, RoadCorridor]:
        """Resolve or create parent `RoadCorridor` rows keyed deterministically by OSM way ID."""
        if not sa_inspect(session.get_bind()).has_table("road_corridors"):
            return {}

        grouped: Dict[int, Dict[str, object]] = {}
        for rec, regions in zip(chunk, chunk_regions):
            if rec.primary_osm_way_id is None or int(rec.primary_osm_way_id) <= 0:
                continue
            wid = int(rec.primary_osm_way_id)
            entry = grouped.get(wid)
            if entry is None:
                raw_tags: Dict[str, str] = {}
                if rec.raw_tags_json:
                    try:
                        parsed = json.loads(rec.raw_tags_json)
                        if isinstance(parsed, dict):
                            raw_tags = {str(k): str(v) for k, v in parsed.items()}
                    except Exception:
                        raw_tags = {}
                wmeta = (way_geometries or {}).get(wid)
                road_name_mr = (
                    str(wmeta.get("road_name_mr"))[:255]
                    if wmeta and wmeta.get("road_name_mr")
                    else (str(raw_tags["name:mr"]).strip()[:255] if raw_tags.get("name:mr") else None)
                )
                road_name_gu = (
                    str(wmeta.get("road_name_gu"))[:255]
                    if wmeta and wmeta.get("road_name_gu")
                    else (str(raw_tags["name:gu"]).strip()[:255] if raw_tags.get("name:gu") else None)
                )
                road_name = (
                    wmeta.get("road_name")
                    if wmeta and wmeta.get("road_name")
                    else rec.road_name
                )
                road_type = (
                    str(wmeta.get("road_type"))[:64]
                    if wmeta and wmeta.get("road_type")
                    else (str(rec.highway)[:64] if rec.highway else None)
                )
                entry = {
                    "road_name": road_name,
                    "road_name_mr": road_name_mr,
                    "road_name_gu": road_name_gu,
                    "road_type": road_type,
                    "regions": dict(regions),
                    "min_lon": float(wmeta["min_lon"]) if wmeta and wmeta.get("min_lon") is not None else float(rec.min_lon),
                    "min_lat": float(wmeta["min_lat"]) if wmeta and wmeta.get("min_lat") is not None else float(rec.min_lat),
                    "max_lon": float(wmeta["max_lon"]) if wmeta and wmeta.get("max_lon") is not None else float(rec.max_lon),
                    "max_lat": float(wmeta["max_lat"]) if wmeta and wmeta.get("max_lat") is not None else float(rec.max_lat),
                    "geometry": str(wmeta["geometry"]) if wmeta and wmeta.get("geometry") else None,
                    "seg_wkts": [rec.wkt_geometry],
                    "has_explicit_geom": bool(wmeta and wmeta.get("geometry")),
                }
                grouped[wid] = entry
            else:
                if not entry["has_explicit_geom"]:
                    entry["min_lon"] = min(float(entry["min_lon"]), float(rec.min_lon))
                    entry["min_lat"] = min(float(entry["min_lat"]), float(rec.min_lat))
                    entry["max_lon"] = max(float(entry["max_lon"]), float(rec.max_lon))
                    entry["max_lat"] = max(float(entry["max_lat"]), float(rec.max_lat))
                    entry["seg_wkts"].append(rec.wkt_geometry)

        if not grouped:
            return {}

        ext_ids = [str(wid) for wid in grouped.keys()]
        existing_corridors = {
            row.external_road_id: row
            for row in session.execute(
                select(RoadCorridor).where(
                    RoadCorridor.source_system == "osm",
                    RoadCorridor.external_road_id.in_(ext_ids),
                )
            ).scalars()
            if row.external_road_id is not None
        }

        corridors_by_way: Dict[int, RoadCorridor] = {}
        new_corridors: List[RoadCorridor] = []

        for wid, info in grouped.items():
            ext_id = str(wid)
            geom_wkt = info["geometry"]
            if geom_wkt is None and info["seg_wkts"]:
                try:
                    lines = []
                    for w in info["seg_wkts"]:
                        g = shapely_wkt.loads(w)
                        if g.geom_type == "LineString":
                            lines.append(g)
                        elif g.geom_type == "MultiLineString":
                            lines.extend(list(g.geoms))
                    if len(lines) == 1:
                        geom_wkt = lines[0].wkt
                    elif len(lines) > 1:
                        merged = linemerge(lines)
                        geom_wkt = merged.wkt if not merged.is_empty else MultiLineString(lines).wkt
                except Exception:
                    geom_wkt = info["seg_wkts"][0]

            r = info["regions"]
            best_region_id = (
                r.get("municipality_region_id")
                or r.get("subdistrict_region_id")
                or r.get("district_region_id")
                or r.get("state_region_id")
                or r.get("country_region_id")
            )

            existing = existing_corridors.get(ext_id)
            if existing is not None:
                existing.road_name = info["road_name"]
                if info["road_name_mr"] is not None:
                    existing.road_name_mr = info["road_name_mr"]
                if info["road_name_gu"] is not None:
                    existing.road_name_gu = info["road_name_gu"]
                if info["road_type"] is not None:
                    existing.road_type = info["road_type"]
                if info["has_explicit_geom"] and geom_wkt:
                    existing.geometry = geom_wkt
                    existing.min_lon = float(info["min_lon"])
                    existing.min_lat = float(info["min_lat"])
                    existing.max_lon = float(info["max_lon"])
                    existing.max_lat = float(info["max_lat"])
                else:
                    if existing.geometry is None and geom_wkt:
                        existing.geometry = geom_wkt
                    existing.min_lon = (
                        min(float(existing.min_lon), float(info["min_lon"]))
                        if existing.min_lon is not None
                        else float(info["min_lon"])
                    )
                    existing.min_lat = (
                        min(float(existing.min_lat), float(info["min_lat"]))
                        if existing.min_lat is not None
                        else float(info["min_lat"])
                    )
                    existing.max_lon = (
                        max(float(existing.max_lon), float(info["max_lon"]))
                        if existing.max_lon is not None
                        else float(info["max_lon"])
                    )
                    existing.max_lat = (
                        max(float(existing.max_lat), float(info["max_lat"]))
                        if existing.max_lat is not None
                        else float(info["max_lat"])
                    )
                if existing.region_id is None and best_region_id is not None:
                    existing.region_id = best_region_id
                for col in (
                    "country_region_id",
                    "state_region_id",
                    "district_region_id",
                    "subdistrict_region_id",
                    "municipality_region_id",
                ):
                    if getattr(existing, col) is None and r.get(col) is not None:
                        setattr(existing, col, r.get(col))
                existing.active = True
                corridors_by_way[wid] = existing
                continue

            corridor_id = str(uuid.uuid4())
            corridor = RoadCorridor(
                road_id=corridor_id,
                road_code=generate_road_code(
                    source_system="osm",
                    external_road_id=ext_id,
                    road_id=corridor_id,
                ),
                road_name=info["road_name"],
                road_name_mr=info["road_name_mr"],
                road_name_gu=info["road_name_gu"],
                region_id=best_region_id,
                country_region_id=r.get("country_region_id"),
                state_region_id=r.get("state_region_id"),
                district_region_id=r.get("district_region_id"),
                subdistrict_region_id=r.get("subdistrict_region_id"),
                municipality_region_id=r.get("municipality_region_id"),
                source_system="osm",
                external_road_id=ext_id,
                road_type=info["road_type"],
                geometry=geom_wkt,
                min_lon=float(info["min_lon"]),
                min_lat=float(info["min_lat"]),
                max_lon=float(info["max_lon"]),
                max_lat=float(info["max_lat"]),
                active=True,
            )
            new_corridors.append(corridor)
            corridors_by_way[wid] = corridor

        if new_corridors:
            session.add_all(new_corridors)
            session.flush()
        return corridors_by_way

    def _flush_segment_chunk(
        self,
        chunk: List[SegmentedRoadRecord],
        batch_id: str,
        tree: Optional[STRtree],
        meta: List[Dict[str, Optional[str]]],
        default_regions: Optional[Dict[str, Optional[str]]] = None,
        way_geometries: Optional[Dict[int, Dict[str, object]]] = None,
    ) -> Tuple[int, int]:
        if not chunk:
            return 0, 0
        inserted = 0
        updated = 0
        keys = [s.segment_key for s in chunk]
        chunk_regions = [
            self._resolve_segment_regions(rec, tree, meta, default_regions) for rec in chunk
        ]
        with self.db.session() as session:
            with session.begin():
                corridors_by_way = self._upsert_parent_corridors(
                    session,
                    chunk,
                    chunk_regions,
                    way_geometries=way_geometries,
                )
                existing_map = {
                    seg.segment_key: seg
                    for seg in session.execute(
                        select(RoadSegment).where(RoadSegment.segment_key.in_(keys))
                    ).scalars()
                }
                new_segments: List[RoadSegment] = []
                new_sources: List[RoadSegmentSource] = []

                for rec, regions in zip(chunk, chunk_regions):
                    corridor = (
                        corridors_by_way.get(int(rec.primary_osm_way_id))
                        if rec.primary_osm_way_id is not None and int(rec.primary_osm_way_id) > 0
                        else None
                    )
                    existing = existing_map.get(rec.segment_key)
                    if existing is not None:
                        if corridor is not None and existing.road_id is None:
                            existing.road_id = corridor.road_id
                        existing.road_name = rec.road_name
                        existing.road_ref = rec.road_ref
                        existing.osm_way_ids = rec.osm_way_ids_json
                        existing.primary_osm_way_id = rec.primary_osm_way_id
                        existing.highway = rec.highway
                        existing.network_layer = rec.network_layer
                        existing.surface = rec.surface
                        existing.smoothness = rec.smoothness
                        existing.width_m = rec.width_m
                        existing.lanes = rec.lanes
                        existing.maxspeed = rec.maxspeed
                        existing.oneway = rec.oneway
                        existing.access = rec.access
                        existing.bridge = rec.bridge
                        existing.tunnel = rec.tunnel
                        existing.layer = rec.layer
                        existing.service_type = rec.service_type
                        existing.geometry = rec.wkt_geometry
                        existing.min_lon = rec.min_lon
                        existing.min_lat = rec.min_lat
                        existing.max_lon = rec.max_lon
                        existing.max_lat = rec.max_lat
                        existing.segment_length_m = rec.segment_length_m
                        existing.country_region_id = regions["country_region_id"]
                        existing.state_region_id = regions["state_region_id"]
                        existing.district_region_id = regions["district_region_id"]
                        existing.subdistrict_region_id = regions["subdistrict_region_id"]
                        existing.municipality_region_id = regions["municipality_region_id"]
                        existing.geometry_version = int(existing.geometry_version) + 1
                        existing.import_batch_id = batch_id
                        existing.active = True
                        updated += 1
                        continue

                    seg_id = str(uuid.uuid4())
                    new_segments.append(
                        RoadSegment(
                            segment_id=seg_id,
                            road_id=corridor.road_id if corridor is not None else None,
                            segment_key=rec.segment_key,
                            road_name=rec.road_name,
                            road_ref=rec.road_ref,
                            osm_way_ids=rec.osm_way_ids_json,
                            primary_osm_way_id=rec.primary_osm_way_id,
                            highway=rec.highway,
                            network_layer=rec.network_layer,
                            surface=rec.surface,
                            smoothness=rec.smoothness,
                            width_m=rec.width_m,
                            lanes=rec.lanes,
                            maxspeed=rec.maxspeed,
                            oneway=rec.oneway,
                            access=rec.access,
                            bridge=rec.bridge,
                            tunnel=rec.tunnel,
                            layer=rec.layer,
                            service_type=rec.service_type,
                            geometry=rec.wkt_geometry,
                            min_lon=rec.min_lon,
                            min_lat=rec.min_lat,
                            max_lon=rec.max_lon,
                            max_lat=rec.max_lat,
                            segment_length_m=rec.segment_length_m,
                            country_code="IN",
                            country_region_id=regions["country_region_id"],
                            state_region_id=regions["state_region_id"],
                            district_region_id=regions["district_region_id"],
                            subdistrict_region_id=regions["subdistrict_region_id"],
                            municipality_region_id=regions["municipality_region_id"],
                            condition=rec.condition,
                            assessment_status=rec.assessment_status,
                            maintenance_priority=rec.maintenance_priority,
                            import_batch_id=batch_id,
                            active=True,
                        )
                    )
                    new_sources.append(
                        RoadSegmentSource(
                            segment_id=seg_id,
                            source_type="osm_way",
                            osm_way_id=rec.primary_osm_way_id,
                            start_node_id=rec.start_node_id,
                            end_node_id=rec.end_node_id,
                            node_ids_json=rec.node_ids_json,
                            raw_tags_json=rec.raw_tags_json,
                            import_batch_id=batch_id,
                        )
                    )
                    inserted += 1

                if new_segments:
                    session.add_all(new_segments)
                    session.flush()
                    session.add_all(new_sources)

                if sa_inspect(session.get_bind()).has_table("road_way_metadata"):
                    way_tags_by_id: Dict[int, Dict[str, str]] = {}
                    for rec in chunk:
                        wid = int(rec.primary_osm_way_id)
                        if wid not in way_tags_by_id and rec.raw_tags_json:
                            try:
                                parsed = json.loads(rec.raw_tags_json)
                                if isinstance(parsed, dict):
                                    way_tags_by_id[wid] = {str(k): str(v) for k, v in parsed.items()}
                            except Exception:
                                pass
                    if way_tags_by_id:
                        existing_meta = {
                            m.osm_way_id: m
                            for m in session.execute(
                                select(RoadWayMetadata).where(
                                    RoadWayMetadata.osm_way_id.in_(list(way_tags_by_id.keys()))
                                )
                            ).scalars()
                        }
                        new_meta: List[RoadWayMetadata] = []
                        for wid, wtags in way_tags_by_id.items():
                            fields = build_way_metadata_fields(wtags)
                            if fields is None:
                                continue
                            m_row = existing_meta.get(wid)
                            if m_row is not None:
                                for col, val in fields.items():
                                    setattr(m_row, col, val)
                            else:
                                new_meta.append(RoadWayMetadata(osm_way_id=wid, **fields))
                        if new_meta:
                            session.add_all(new_meta)
        return inserted, updated

    def _upsert_partition(
        self,
        batch_key: str,
        pkey: str,
        batch_id: str,
        tree: Optional[STRtree],
        meta: List[Dict[str, Optional[str]]],
    ) -> Dict[str, int]:
        from .segmentation import segment_way

        ppath = os.path.join(self.parts_dir, f"{batch_key}__{pkey}.jsonl")
        ways_count = 0
        segments_count = 0
        inserted = 0
        updated = 0
        seg_buffer: List[SegmentedRoadRecord] = []
        way_geometries: Dict[int, Dict[str, object]] = {}

        with open(ppath, "r", encoding="utf-8") as pfh:
            for line in pfh:
                row = json.loads(line)
                ways_count += 1
                way = ExtractedRoadWay(
                    osm_way_id=int(row["id"]),
                    node_ids=[int(n) for n in row["n"]],
                    coords=[(float(x), float(y)) for x, y in row["c"]],
                    tags=row["t"],
                )
                junc_set = {int(j) for j in row.get("j", [])}
                segs = segment_way(way, junc_set, max_segment_length_m=self.max_segment_length_m)
                if segs:
                    wmeta = self._extract_way_corridor_meta(way.osm_way_id, way.coords, way.tags)
                    if wmeta is not None:
                        way_geometries[way.osm_way_id] = wmeta
                segments_count += len(segs)
                seg_buffer.extend(segs)
                if len(seg_buffer) >= self.db_batch_size:
                    ins, upd = self._flush_segment_chunk(
                        seg_buffer,
                        batch_id,
                        tree,
                        meta,
                        way_geometries=way_geometries,
                    )
                    inserted += ins
                    updated += upd
                    seg_buffer.clear()
                    way_geometries.clear()

        if seg_buffer:
            ins, upd = self._flush_segment_chunk(
                seg_buffer,
                batch_id,
                tree,
                meta,
                way_geometries=way_geometries,
            )
            inserted += ins
            updated += upd
            seg_buffer.clear()
            way_geometries.clear()

        return {
            "ways": ways_count,
            "segments": segments_count,
            "inserted": inserted,
            "updated": updated,
        }

    # ------------------------------------------------------------------ Measurement & Reconcile
    def _measure_mysql_gis_storage_mb(self) -> Optional[Dict[str, float]]:
        with self.db.session() as session:
            bind = session.get_bind()
            dialect = bind.dialect.name
            if dialect == "sqlite":
                db_path = getattr(bind.url, "database", None)
                if db_path and os.path.isfile(db_path):
                    return {"sqlite_file_total": round(os.path.getsize(db_path) / (1024 * 1024), 3)}
                return None
            if dialect != "mysql":
                return None
            rows = session.execute(
                text(
                    "SELECT table_name, "
                    "ROUND((data_length + index_length) / (1024 * 1024), 3) AS total_mb "
                    "FROM information_schema.tables "
                    "WHERE table_schema = DATABASE() "
                    "AND table_name IN ('admin_regions', 'road_segments', 'road_segment_sources')"
                )
            ).all()
            return {r[0]: float(r[1] or 0.0) for r in rows}

    def _archive_missing_segments(self, batch_id: str) -> int:
        """
        Safely mark segments not seen in this complete national import as `active=False`
        without deleting any historical reports or assessments.
        """
        with self.db.session() as session:
            with session.begin():
                res = session.execute(
                    text(
                        "UPDATE road_segments SET active = 0 "
                        "WHERE active = 1 AND (import_batch_id IS NULL OR import_batch_id != :bid)"
                    ),
                    {"bid": batch_id},
                )
                return int(res.rowcount or 0)

    def coverage_report(self) -> Dict[str, object]:
        """Compute genuine database-backed per-state/UT road and segment coverage statistics."""
        with self.db.session() as session:
            total_segments = int(
                session.scalar(
                    select(func.count()).select_from(RoadSegment).where(RoadSegment.active.is_(True))
                )
                or 0
            )
            total_len_m = float(
                session.scalar(
                    select(func.coalesce(func.sum(RoadSegment.segment_length_m), 0.0)).where(
                        RoadSegment.active.is_(True)
                    )
                )
                or 0.0
            )
            unassigned = int(
                session.scalar(
                    select(func.count())
                    .select_from(RoadSegment)
                    .where(RoadSegment.active.is_(True), RoadSegment.state_region_id.is_(None))
                )
                or 0
            )
            rows = session.execute(
                select(
                    AdminRegion.region_id,
                    AdminRegion.name,
                    AdminRegion.region_type,
                    AdminRegion.lgd_code,
                    func.count(RoadSegment.segment_id),
                    func.coalesce(func.sum(RoadSegment.segment_length_m), 0.0),
                )
                .outerjoin(
                    RoadSegment,
                    (RoadSegment.state_region_id == AdminRegion.region_id)
                    & (RoadSegment.active.is_(True)),
                )
                .where(AdminRegion.region_type.in_(("state", "union_territory")))
                .group_by(
                    AdminRegion.region_id,
                    AdminRegion.name,
                    AdminRegion.region_type,
                    AdminRegion.lgd_code,
                )
                .order_by(AdminRegion.name.asc())
            ).all()

            states = [
                {
                    "region_id": r[0],
                    "name": r[1],
                    "region_type": r[2],
                    "lgd_code": r[3],
                    "segment_count": int(r[4] or 0),
                    "total_length_km": round(float(r[5] or 0.0) / 1000.0, 3),
                }
                for r in rows
            ]
            return {
                "total_active_segments": total_segments,
                "total_length_km": round(total_len_m / 1000.0, 3),
                "unassigned_state_segments": unassigned,
                "states_and_uts_count": len(states),
                "states_and_uts": states,
            }

    # ------------------------------------------------------------------ Public run entrypoint
    def run_import(
        self,
        pbf_path: str,
        batch_key: str = "india_latest",
        resume: bool = True,
        max_partitions: Optional[int] = None,
        estimate_capacity_only: bool = False,
        partition_filter: Optional[Sequence[str]] = None,
        archive_missing_on_complete: bool = True,
        progress_cb: Optional[Callable[[str, Dict[str, object]], None]] = None,
    ) -> Dict[str, object]:
        t0 = time.monotonic()
        if not os.path.isfile(pbf_path):
            raise FileNotFoundError(f"PBF file not found: {pbf_path}")

        self.db.create_all()
        pbf_info = verify_pbf_md5(pbf_path)
        header_info = read_pbf_header(pbf_path)
        cap_before = check_system_capacity(self.work_dir)

        ckpt = self._load_checkpoint(batch_key) if resume else {
            "stage": "init",
            "completed_partitions": [],
            "failed_partitions": {},
            "partition_stats": {},
        }
        batch_id = ckpt.get("import_batch_id") or str(uuid.uuid4())
        ckpt["import_batch_id"] = batch_id
        self._save_checkpoint(batch_key, ckpt)

        with self.db.session() as session:
            with session.begin():
                existing_batch = session.get(GisImportBatch, batch_id)
                if existing_batch is None:
                    session.add(
                        GisImportBatch(
                            import_batch_id=batch_id,
                            source="geofabrik_osm",
                            source_version=str(header_info.get("replication_sequence") or ""),
                            file_checksum=pbf_info["md5"],
                            file_size_bytes=pbf_info["file_size_bytes"],
                            partition_key=batch_key,
                            processing_status="running",
                        )
                    )

        files = self._prepare_pbf_work_files(pbf_path, batch_key, ckpt)

        boundary_stats = None
        if not ckpt.get("boundaries_imported"):
            boundary_stats = self._import_boundaries(files, batch_id)
            ckpt["boundaries_imported"] = True
            ckpt["boundary_stats"] = boundary_stats
            self._save_checkpoint(batch_key, ckpt)
        else:
            boundary_stats = ckpt.get("boundary_stats")

        all_partitions = self._build_spatial_partitions(files, batch_key, ckpt)
        completed: Set[str] = set(ckpt.get("completed_partitions", []))
        pending = [p for p in all_partitions if p not in completed]
        if partition_filter:
            wanted = set(partition_filter)
            pending = [p for p in pending if p in wanted]
        if estimate_capacity_only:
            pending = pending[:1]
        elif max_partitions is not None:
            pending = pending[:max_partitions]

        tree, meta = self._load_region_spatial_index()
        ckpt["stage"] = "importing"
        self._save_checkpoint(batch_key, ckpt)

        total_inserted = 0
        total_updated = 0
        total_errors = 0

        for pkey in pending:
            try:
                stats = self._upsert_partition(batch_key, pkey, batch_id, tree, meta)
                completed.add(pkey)
                total_inserted += stats["inserted"]
                total_updated += stats["updated"]
                ckpt["completed_partitions"] = sorted(completed)
                ckpt["partition_stats"][pkey] = stats
                self._save_checkpoint(batch_key, ckpt)
                if progress_cb:
                    progress_cb(pkey, stats)
            except Exception as exc:
                total_errors += 1
                ckpt["failed_partitions"][pkey] = str(exc)
                self._save_checkpoint(batch_key, ckpt)
                logger.exception("Partition %s failed", pkey)

        fully_done = len(completed) == len(all_partitions) and not ckpt["failed_partitions"]
        archived_count = 0
        if fully_done and archive_missing_on_complete:
            archived_count = self._archive_missing_segments(batch_id)

        storage_mb = self._measure_mysql_gis_storage_mb()
        capacity_estimate = None
        if storage_mb is not None and len(completed) > 0:
            total_part_bytes = sum(
                os.path.getsize(os.path.join(self.parts_dir, f"{batch_key}__{p}.jsonl"))
                for p in all_partitions
                if os.path.isfile(os.path.join(self.parts_dir, f"{batch_key}__{p}.jsonl"))
            )
            done_part_bytes = sum(
                os.path.getsize(os.path.join(self.parts_dir, f"{batch_key}__{p}.jsonl"))
                for p in completed
                if os.path.isfile(os.path.join(self.parts_dir, f"{batch_key}__{p}.jsonl"))
            )
            used_mb = sum(storage_mb.values())
            if "admin_regions" in storage_mb and done_part_bytes > 0:
                seg_mb = storage_mb.get("road_segments", 0.0) + storage_mb.get("road_segment_sources", 0.0)
                est_total_gb = (
                    storage_mb["admin_regions"] + (seg_mb * (total_part_bytes / done_part_bytes))
                ) / 1024.0
            elif done_part_bytes > 0 and total_part_bytes > 0:
                est_total_gb = (used_mb * (total_part_bytes / done_part_bytes)) / 1024.0
            else:
                est_total_gb = (used_mb / len(completed)) * len(all_partitions) / 1024.0
            capacity_estimate = {
                "measured_partitions": len(completed),
                "total_partitions": len(all_partitions),
                "completed_partition_bytes": done_part_bytes,
                "total_partition_bytes": total_part_bytes,
                "measured_storage_mb": storage_mb,
                "estimated_full_national_gb": round(est_total_gb, 2),
                "estimated_with_35pct_buffer_gb": round(est_total_gb * 1.35, 2),
            }

        status = "completed" if fully_done else "partial"
        if fully_done:
            ckpt["stage"] = "completed"
            self._save_checkpoint(batch_key, ckpt)

        with self.db.session() as session:
            with session.begin():
                batch = session.get(GisImportBatch, batch_id)
                if batch:
                    batch.processing_status = status
                    batch.total_objects = int(ckpt.get("road_ways_count", 0))
                    batch.inserted_count = int(batch.inserted_count) + total_inserted
                    batch.updated_count = int(batch.updated_count) + total_updated
                    batch.archived_count = int(batch.archived_count) + archived_count
                    batch.error_count = int(batch.error_count) + total_errors
                    batch.checkpoint_json = json.dumps(
                        {
                            "completed_partitions": len(completed),
                            "total_partitions": len(all_partitions),
                            "pending_partitions": len(all_partitions) - len(completed),
                        }
                    )
                    if fully_done:
                        batch.completion_time = _utc_now()

        return {
            "import_batch_id": batch_id,
            "status": status,
            "elapsed_seconds": round(time.monotonic() - t0, 2),
            "pbf": pbf_info,
            "header": header_info,
            "system_capacity": cap_before,
            "boundaries": boundary_stats,
            "partitions": {
                "total": len(all_partitions),
                "completed": len(completed),
                "pending": len(all_partitions) - len(completed),
                "failed": ckpt["failed_partitions"],
            },
            "run_counts": {
                "inserted_segments": total_inserted,
                "updated_segments": total_updated,
                "archived_segments": archived_count,
                "errors": total_errors,
            },
            "capacity_estimate": capacity_estimate,
            "coverage": self.coverage_report(),
        }

    # ------------------------------------------------------------------ Selective Regional Activation
    def _ensure_target_region_record(
        self, target: VerifiedTargetRegion, batch_id: str
    ) -> Tuple[str, Dict[str, Optional[str]]]:
        """
        Upsert `target` in `admin_regions`, resolve parent hierarchy (`India` -> State -> District),
        register source & slug mappings, and return `(region_uuid, default_region_ids)`.
        """
        now = _utc_now()
        with self.db.session() as session:
            with session.begin():
                country = session.scalar(
                    select(AdminRegion).where(AdminRegion.region_type == "country").limit(1)
                )
                state = None
                if target.state_lgd_code:
                    state = session.scalar(
                        select(AdminRegion).where(
                            AdminRegion.region_type.in_(("state", "union_territory")),
                            AdminRegion.lgd_code == target.state_lgd_code,
                        )
                    )
                if state is None and target.state_name:
                    state = session.scalar(
                        select(AdminRegion).where(
                            AdminRegion.region_type.in_(("state", "union_territory")),
                            AdminRegion.name_key == normalize_region_key(target.state_name),
                        )
                    )

                district = None
                if target.district_lgd_code:
                    district = session.scalar(
                        select(AdminRegion).where(
                            AdminRegion.region_type == "district",
                            AdminRegion.lgd_code == target.district_lgd_code,
                        )
                    )
                if district is None and target.district_name:
                    district = session.scalar(
                        select(AdminRegion).where(
                            AdminRegion.region_type == "district",
                            AdminRegion.name_key == normalize_region_key(target.district_name),
                        )
                    )

                existing_obj = (
                    session.get(AdminRegion, target.existing_region_id)
                    if target.existing_region_id
                    else None
                )
                if existing_obj is None:
                    mapped_id = session.scalar(
                        select(GisSourceMapping.srams_id).where(
                            GisSourceMapping.entity_type == "admin_region",
                            GisSourceMapping.source_system == "srams_region_slug",
                            GisSourceMapping.external_id == target.region_slug,
                        )
                    )
                    if mapped_id:
                        existing_obj = session.get(AdminRegion, mapped_id)
                if existing_obj is None and target.osm_relation_id is not None:
                    existing_obj = session.scalar(
                        select(AdminRegion).where(
                            AdminRegion.osm_relation_id == target.osm_relation_id
                        )
                    )

                parent_id = (
                    district.region_id
                    if district and target.admin_level > 5
                    else (state.region_id if state and target.admin_level > 4 else (country.region_id if country else None))
                )

                if existing_obj is None:
                    reg_uuid = str(uuid.uuid4())
                    existing_obj = AdminRegion(
                        region_id=reg_uuid,
                        name=target.name,
                        name_key=normalize_region_key(target.name),
                        region_type=target.region_type,
                        admin_level=target.admin_level,
                        parent_region_id=parent_id,
                        country_code=target.country_code,
                        osm_relation_id=target.osm_relation_id,
                        lgd_code=target.lgd_code,
                        lgd_match_status="verified" if target.lgd_code else "unmatched",
                        geometry=target.wkt_geometry,
                        min_lon=target.min_lon,
                        min_lat=target.min_lat,
                        max_lon=target.max_lon,
                        max_lat=target.max_lat,
                        source=target.source[:64],
                        verification_status="verified",
                        activation_status="active",
                        activated_at=now,
                        import_batch_id=batch_id,
                    )
                    session.add(existing_obj)
                    session.flush()
                else:
                    reg_uuid = existing_obj.region_id
                    existing_obj.name = target.name
                    existing_obj.name_key = normalize_region_key(target.name)
                    existing_obj.region_type = target.region_type
                    existing_obj.admin_level = target.admin_level
                    if parent_id and existing_obj.region_id != parent_id:
                        existing_obj.parent_region_id = parent_id
                    existing_obj.geometry = target.wkt_geometry
                    existing_obj.min_lon = target.min_lon
                    existing_obj.min_lat = target.min_lat
                    existing_obj.max_lon = target.max_lon
                    existing_obj.max_lat = target.max_lat
                    existing_obj.source = target.source[:64]
                    existing_obj.verification_status = "verified"
                    existing_obj.activation_status = "active"
                    existing_obj.activated_at = existing_obj.activated_at or now
                    existing_obj.import_batch_id = batch_id

                # Upsert slug & boundary provenance mappings
                for src_sys, ext_id in (
                    ("srams_region_slug", target.region_slug),
                    (target.source_system, target.boundary_source_id),
                ):
                    mapping_row = session.scalar(
                        select(GisSourceMapping).where(
                            GisSourceMapping.entity_type == "admin_region",
                            GisSourceMapping.source_system == src_sys,
                            GisSourceMapping.external_id == ext_id,
                        )
                    )
                    meta_json = json.dumps(
                        {
                            "name": target.name,
                            "region_type": target.region_type,
                            "area_km2": target.area_km2,
                            "source": target.source,
                        }
                    )
                    if mapping_row is None:
                        session.add(
                            GisSourceMapping(
                                entity_type="admin_region",
                                srams_id=reg_uuid,
                                source_system=src_sys,
                                external_id=ext_id,
                                verification_status="verified",
                                metadata_json=meta_json,
                            )
                        )
                    else:
                        mapping_row.srams_id = reg_uuid
                        mapping_row.verification_status = "verified"
                        mapping_row.metadata_json = meta_json

                defaults = {
                    "country_region_id": country.region_id if country else None,
                    "state_region_id": state.region_id if state else (reg_uuid if target.region_type in {"state", "union_territory"} else None),
                    "district_region_id": district.region_id if district else (reg_uuid if target.region_type == "district" else None),
                    "subdistrict_region_id": reg_uuid if target.region_type == "subdistrict" else None,
                    "municipality_region_id": reg_uuid if target.region_type == "municipality" else None,
                }
        return reg_uuid, defaults

    def _candidate_partition_keys(
        self,
        all_partitions: Sequence[str],
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
    ) -> List[str]:
        """Select spatial partition bins overlapping or adjacent (1-bin margin) to target bbox."""
        step = self.partition_deg
        lat_start = int(math.floor(min_lat / step) * step) - int(step)
        lat_end = int(math.floor(max_lat / step) * step) + int(step)
        lon_start = int(math.floor(min_lon / step) * step) - int(step)
        lon_end = int(math.floor(max_lon / step) * step) + int(step)

        part_set = set(all_partitions)
        selected: List[str] = []
        lat_cur = lat_start
        while lat_cur <= lat_end:
            lon_cur = lon_start
            while lon_cur <= lon_end:
                key = f"lat{int(lat_cur)}_lon{int(lon_cur)}"
                if key in part_set:
                    selected.append(key)
                lon_cur += int(step)
            lat_cur += int(step)
        return sorted(selected)

    def import_region(
        self,
        region_identifier: str,
        pbf_path: str,
        batch_key: str = "india_latest",
        boundary_geojson_path: Optional[str] = None,
        import_national_boundaries: bool = True,
        archive_missing_in_region: bool = True,
    ) -> Dict[str, object]:
        """
        Selectively clip, topologically segment in metric UTM CRS, persist, and activate
        only a target region (e.g. `pune-pmc`) while preserving the national PBF/partition cache.
        """
        t0 = time.monotonic()
        self.db.create_all()

        # Check whether cached partitions are already ready on D: so we do not re-stream 1.6 GiB PBF
        ckpt = self._load_checkpoint(batch_key)
        part_manifest_path = os.path.join(self.parts_dir, f"{batch_key}_manifest.json")
        has_partition_cache = (
            ckpt.get("stage") in {"partitions_ready", "importing", "completed"}
            and os.path.isfile(part_manifest_path)
        )

        # Ensure verified national admin hierarchy exists if requested and DB is empty
        boundary_stats = None
        if import_national_boundaries:
            with self.db.session() as session:
                admin_count = int(session.scalar(select(func.count()).select_from(AdminRegion)) or 0)
            if admin_count == 0:
                if not os.path.isfile(pbf_path):
                    raise FileNotFoundError(f"PBF file not found: {pbf_path}")
                files = self._prepare_pbf_work_files(pbf_path, batch_key, ckpt)
                temp_batch_id = str(uuid.uuid4())
                with self.db.session() as session:
                    with session.begin():
                        session.add(
                            GisImportBatch(
                                import_batch_id=temp_batch_id,
                                source="geofabrik_osm",
                                partition_key=f"{batch_key}:boundaries",
                                processing_status="running",
                            )
                        )
                boundary_stats = self._import_boundaries(files, temp_batch_id)
                with self.db.session() as session:
                    with session.begin():
                        b = session.get(GisImportBatch, temp_batch_id)
                        if b:
                            b.processing_status = "completed"
                            b.inserted_count = boundary_stats.get("inserted_regions", 0)
                            b.completion_time = _utc_now()
                ckpt = self._load_checkpoint(batch_key)
                if not os.path.isfile(part_manifest_path):
                    self._build_spatial_partitions(files, batch_key, ckpt)
                    has_partition_cache = True

        if not has_partition_cache:
            if not os.path.isfile(pbf_path):
                raise FileNotFoundError(f"PBF file not found: {pbf_path}")
            files = self._prepare_pbf_work_files(pbf_path, batch_key, ckpt)
            ckpt = self._load_checkpoint(batch_key)
            all_partitions = self._build_spatial_partitions(files, batch_key, ckpt)
        else:
            with open(part_manifest_path, "r", encoding="utf-8") as fh:
                all_partitions = json.load(fh)

        pbf_info = verify_pbf_md5(pbf_path) if os.path.isfile(pbf_path) else {"path": pbf_path}
        header_info = read_pbf_header(pbf_path) if os.path.isfile(pbf_path) else {}
        cap_before = check_system_capacity(self.work_dir)

        with self.db.session() as session:
            target = resolve_target_region(
                session=session,
                region_identifier=region_identifier,
                boundary_geojson_path=boundary_geojson_path,
            )

        target_geom = make_valid(shapely_wkt.loads(target.wkt_geometry))
        shapely_prepare(target_geom)

        batch_id = str(uuid.uuid4())
        with self.db.session() as session:
            with session.begin():
                session.add(
                    GisImportBatch(
                        import_batch_id=batch_id,
                        source=target.source[:64],
                        source_version=str(header_info.get("replication_sequence") or target.boundary_source_id),
                        file_checksum=pbf_info.get("md5"),
                        file_size_bytes=pbf_info.get("file_size_bytes"),
                        partition_key=f"region:{target.region_slug}",
                        processing_status="running",
                        notes=json.dumps({"target_region": target.name, "area_km2": target.area_km2}),
                    )
                )

        region_uuid, default_regions = self._ensure_target_region_record(target, batch_id)
        with self.db.session() as session:
            with session.begin():
                b = session.get(GisImportBatch, batch_id)
                if b:
                    b.region_id = region_uuid

        candidate_pkeys = self._candidate_partition_keys(
            all_partitions, target.min_lon, target.min_lat, target.max_lon, target.max_lat
        )

        clipped_parts: List[ClippedRoadPart] = []
        scanned_ways = 0
        intersecting_way_ids: Set[int] = set()

        for pkey in candidate_pkeys:
            ppath = os.path.join(self.parts_dir, f"{batch_key}__{pkey}.jsonl")
            if not os.path.isfile(ppath):
                continue
            with open(ppath, "r", encoding="utf-8") as pfh:
                for line in pfh:
                    row = json.loads(line)
                    scanned_ways += 1
                    coords = [(float(x), float(y)) for x, y in row["c"]]
                    way = ExtractedRoadWay(
                        osm_way_id=int(row["id"]),
                        node_ids=[int(n) for n in row["n"]],
                        coords=coords,
                        tags=row["t"],
                    )
                    junc_set = {int(j) for j in row.get("j", [])}
                    parts = clip_way_to_boundary(way, target_geom, global_junction_nodes=junc_set)
                    if parts:
                        intersecting_way_ids.add(way.osm_way_id)
                        clipped_parts.extend(parts)

        segments = segment_clipped_road_network(
            clipped_parts, max_segment_length_m=self.max_segment_length_m
        )

        way_geometries: Dict[int, Dict[str, object]] = {}
        parts_by_way: Dict[int, List[ClippedRoadPart]] = defaultdict(list)
        for part in clipped_parts:
            if len(part.coords) >= 2:
                parts_by_way[int(part.osm_way_id)].append(part)
        for wid, wparts in parts_by_way.items():
            lines = [LineString(p.coords) for p in wparts if len(p.coords) >= 2]
            if not lines:
                continue
            merged_geom = lines[0] if len(lines) == 1 else linemerge(lines)
            if merged_geom.is_empty:
                merged_geom = MultiLineString(lines)
            min_lon, min_lat, max_lon, max_lat = merged_geom.bounds
            tags = wparts[0].tags
            road_name = (
                tags.get("name")
                or tags.get("name:en")
                or tags.get("alt_name")
                or tags.get("official_name")
                or None
            )
            way_geometries[wid] = {
                "osm_way_id": wid,
                "geometry": merged_geom.wkt,
                "min_lon": float(min_lon),
                "min_lat": float(min_lat),
                "max_lon": float(max_lon),
                "max_lat": float(max_lat),
                "road_name": str(road_name).strip()[:255] if road_name else None,
                "road_name_mr": str(tags["name:mr"]).strip()[:255] if tags.get("name:mr") else None,
                "road_name_gu": str(tags["name:gu"]).strip()[:255] if tags.get("name:gu") else None,
                "road_type": str(tags["highway"]).strip()[:64] if tags.get("highway") else None,
            }

        tree, meta = self._load_region_spatial_index()
        inserted = 0
        updated = 0
        for i in range(0, len(segments), self.db_batch_size):
            chunk = segments[i : i + self.db_batch_size]
            ins, upd = self._flush_segment_chunk(
                chunk,
                batch_id,
                tree,
                meta,
                default_regions=default_regions,
                way_geometries=way_geometries,
            )
            inserted += ins
            updated += upd

        archived = 0
        if archive_missing_in_region:
            region_col = (
                "municipality_region_id"
                if target.region_type == "municipality"
                else (
                    "subdistrict_region_id"
                    if target.region_type == "subdistrict"
                    else ("district_region_id" if target.region_type == "district" else "state_region_id")
                )
            )
            with self.db.session() as session:
                with session.begin():
                    res = session.execute(
                        text(
                            f"UPDATE road_segments SET active = 0 "
                            f"WHERE active = 1 AND {region_col} = :rid AND import_batch_id != :bid"
                        ),
                        {"rid": region_uuid, "bid": batch_id},
                    )
                    archived = int(res.rowcount or 0)

        # Checkpoint SQLite WAL if SQLite so file size measurement is exact
        if self.db.engine is not None and self.db.engine.dialect.name == "sqlite":
            with self.db.engine.begin() as conn:
                conn.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")

        storage_mb = self._measure_mysql_gis_storage_mb()
        with self.db.session() as session:
            reg_seg_count = int(
                session.scalar(
                    select(func.count())
                    .select_from(RoadSegment)
                    .where(RoadSegment.active.is_(True))
                )
                or 0
            )
            reg_len_m = float(
                session.scalar(
                    select(func.coalesce(func.sum(RoadSegment.segment_length_m), 0.0)).where(
                        RoadSegment.active.is_(True)
                    )
                )
                or 0.0
            )

        with self.db.session() as session:
            with session.begin():
                b = session.get(GisImportBatch, batch_id)
                if b:
                    b.processing_status = "completed"
                    b.total_objects = len(intersecting_way_ids)
                    b.inserted_count = inserted
                    b.updated_count = updated
                    b.archived_count = archived
                    b.completion_time = _utc_now()

        sqlite_total_mb = storage_mb.get("sqlite_file_total") if storage_mb else None
        # Regional MySQL projection (~1.65x SQLite for GEOMETRY SRID 4326 + SPATIAL INDEX + B-trees)
        projected_mysql_gb = (
            round((sqlite_total_mb * 1.65) / 1024.0, 3) if sqlite_total_mb is not None else None
        )

        return {
            "import_batch_id": batch_id,
            "status": "completed",
            "elapsed_seconds": round(time.monotonic() - t0, 2),
            "target_region": {
                "region_id": region_uuid,
                "region_slug": target.region_slug,
                "name": target.name,
                "region_type": target.region_type,
                "admin_level": target.admin_level,
                "area_km2": target.area_km2,
                "source": target.source,
                "source_system": target.source_system,
                "boundary_source_id": target.boundary_source_id,
                "bbox": [target.min_lon, target.min_lat, target.max_lon, target.max_lat],
            },
            "system_capacity": cap_before,
            "boundaries_imported": boundary_stats,
            "partitions_scanned": candidate_pkeys,
            "scanned_partition_ways": scanned_ways,
            "intersecting_osm_ways": len(intersecting_way_ids),
            "clipped_way_parts": len(clipped_parts),
            "generated_segments": len(segments),
            "run_counts": {
                "inserted_segments": inserted,
                "updated_segments": updated,
                "archived_segments": archived,
            },
            "active_database_totals": {
                "total_active_segments": reg_seg_count,
                "total_length_km": round(reg_len_m / 1000.0, 3),
            },
            "storage_mb": storage_mb,
            "projected_mysql_innodb_gb": projected_mysql_gb,
            "projected_mysql_buffered_gb": (
                round(projected_mysql_gb * 1.35, 3) if projected_mysql_gb is not None else None
            ),
            "coverage": self.coverage_report(),
        }
