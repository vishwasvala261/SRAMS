"""
Streaming OpenStreetMap `.osm.pbf` reader with zero full-country in-memory graph.

Uses `pyosmium` if available and permitted by system policy; otherwise falls back to
a native C-accelerated `google.protobuf` (`upb`) + `zlib` + NumPy streaming reader
implementing the official OSM `fileformat.proto` and `osmformat.proto` schemas.
"""

import os
import struct
import sys
import zlib
from dataclasses import dataclass
from typing import Dict, Iterator, List, Optional, Tuple

import numpy as np
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

# `_osmium.pyd` is unsigned and blocked by Windows Smart App Control; use the
# native protobuf+zlib+NumPy PBF parser by default on Windows unless explicitly opted in.
if sys.platform != "win32" or os.environ.get("SRAMS_ENABLE_PYOSMIUM") == "1":
    try:
        import osmium as _osmium  # type: ignore

        HAS_PYOSMIUM = True
    except Exception:
        _osmium = None
        HAS_PYOSMIUM = False
else:
    _osmium = None
    HAS_PYOSMIUM = False


def _build_osm_protobuf_classes():
    """Dynamically register OSM `fileformat.proto` and `osmformat.proto` descriptors."""
    pool = descriptor_pool.DescriptorPool()

    # --- fileformat.proto ---
    ff = descriptor_pb2.FileDescriptorProto()
    ff.name = "fileformat.proto"
    ff.package = "OSMPBF"
    ff.syntax = "proto2"

    blob = ff.message_type.add()
    blob.name = "Blob"
    f = blob.field.add()
    f.name, f.number, f.label, f.type = "raw", 1, f.LABEL_OPTIONAL, f.TYPE_BYTES
    f = blob.field.add()
    f.name, f.number, f.label, f.type = "raw_size", 2, f.LABEL_OPTIONAL, f.TYPE_INT32
    f = blob.field.add()
    f.name, f.number, f.label, f.type = "zlib_data", 3, f.LABEL_OPTIONAL, f.TYPE_BYTES
    f = blob.field.add()
    f.name, f.number, f.label, f.type = "lzma_data", 4, f.LABEL_OPTIONAL, f.TYPE_BYTES

    bh = ff.message_type.add()
    bh.name = "BlobHeader"
    f = bh.field.add()
    f.name, f.number, f.label, f.type = "type", 1, f.LABEL_REQUIRED, f.TYPE_STRING
    f = bh.field.add()
    f.name, f.number, f.label, f.type = "indexdata", 2, f.LABEL_OPTIONAL, f.TYPE_BYTES
    f = bh.field.add()
    f.name, f.number, f.label, f.type = "datasize", 3, f.LABEL_REQUIRED, f.TYPE_INT32

    # --- osmformat.proto ---
    of = descriptor_pb2.FileDescriptorProto()
    of.name = "osmformat.proto"
    of.package = "OSMPBF"
    of.syntax = "proto2"

    hb = of.message_type.add()
    hb.name = "HeaderBlock"
    f = hb.field.add()
    f.name, f.number, f.label, f.type = "required_features", 4, f.LABEL_REPEATED, f.TYPE_STRING
    f = hb.field.add()
    f.name, f.number, f.label, f.type = "optional_features", 5, f.LABEL_REPEATED, f.TYPE_STRING
    f = hb.field.add()
    f.name, f.number, f.label, f.type = "writingprogram", 16, f.LABEL_OPTIONAL, f.TYPE_STRING
    f = hb.field.add()
    f.name, f.number, f.label, f.type = "source", 17, f.LABEL_OPTIONAL, f.TYPE_STRING
    f = hb.field.add()
    f.name, f.number, f.label, f.type = (
        "osmosis_replication_timestamp",
        32,
        f.LABEL_OPTIONAL,
        f.TYPE_INT64,
    )
    f = hb.field.add()
    f.name, f.number, f.label, f.type = (
        "osmosis_replication_sequence_number",
        33,
        f.LABEL_OPTIONAL,
        f.TYPE_INT64,
    )

    st = of.message_type.add()
    st.name = "StringTable"
    f = st.field.add()
    f.name, f.number, f.label, f.type = "s", 1, f.LABEL_REPEATED, f.TYPE_BYTES

    nd = of.message_type.add()
    nd.name = "Node"
    f = nd.field.add()
    f.name, f.number, f.label, f.type = "id", 1, f.LABEL_REQUIRED, f.TYPE_SINT64
    f = nd.field.add()
    f.name, f.number, f.label, f.type = "keys", 2, f.LABEL_REPEATED, f.TYPE_UINT32
    f.options.packed = True
    f = nd.field.add()
    f.name, f.number, f.label, f.type = "vals", 3, f.LABEL_REPEATED, f.TYPE_UINT32
    f.options.packed = True
    f = nd.field.add()
    f.name, f.number, f.label, f.type = "lat", 8, f.LABEL_REQUIRED, f.TYPE_SINT64
    f = nd.field.add()
    f.name, f.number, f.label, f.type = "lon", 9, f.LABEL_REQUIRED, f.TYPE_SINT64

    dn = of.message_type.add()
    dn.name = "DenseNodes"
    f = dn.field.add()
    f.name, f.number, f.label, f.type = "id", 1, f.LABEL_REPEATED, f.TYPE_SINT64
    f.options.packed = True
    f = dn.field.add()
    f.name, f.number, f.label, f.type = "lat", 8, f.LABEL_REPEATED, f.TYPE_SINT64
    f.options.packed = True
    f = dn.field.add()
    f.name, f.number, f.label, f.type = "lon", 9, f.LABEL_REPEATED, f.TYPE_SINT64
    f.options.packed = True
    f = dn.field.add()
    f.name, f.number, f.label, f.type = "keys_vals", 10, f.LABEL_REPEATED, f.TYPE_INT32
    f.options.packed = True

    wy = of.message_type.add()
    wy.name = "Way"
    f = wy.field.add()
    f.name, f.number, f.label, f.type = "id", 1, f.LABEL_REQUIRED, f.TYPE_INT64
    f = wy.field.add()
    f.name, f.number, f.label, f.type = "keys", 2, f.LABEL_REPEATED, f.TYPE_UINT32
    f.options.packed = True
    f = wy.field.add()
    f.name, f.number, f.label, f.type = "vals", 3, f.LABEL_REPEATED, f.TYPE_UINT32
    f.options.packed = True
    f = wy.field.add()
    f.name, f.number, f.label, f.type = "refs", 8, f.LABEL_REPEATED, f.TYPE_SINT64
    f.options.packed = True

    rl = of.message_type.add()
    rl.name = "Relation"
    mt = rl.enum_type.add()
    mt.name = "MemberType"
    for enum_name, enum_num in (("NODE", 0), ("WAY", 1), ("RELATION", 2)):
        ev = mt.value.add()
        ev.name, ev.number = enum_name, enum_num
    f = rl.field.add()
    f.name, f.number, f.label, f.type = "id", 1, f.LABEL_REQUIRED, f.TYPE_INT64
    f = rl.field.add()
    f.name, f.number, f.label, f.type = "keys", 2, f.LABEL_REPEATED, f.TYPE_UINT32
    f.options.packed = True
    f = rl.field.add()
    f.name, f.number, f.label, f.type = "vals", 3, f.LABEL_REPEATED, f.TYPE_UINT32
    f.options.packed = True
    f = rl.field.add()
    f.name, f.number, f.label, f.type = "roles_sid", 8, f.LABEL_REPEATED, f.TYPE_INT32
    f.options.packed = True
    f = rl.field.add()
    f.name, f.number, f.label, f.type = "memids", 9, f.LABEL_REPEATED, f.TYPE_SINT64
    f.options.packed = True
    f = rl.field.add()
    f.name, f.number, f.label, f.type = "types", 10, f.LABEL_REPEATED, f.TYPE_ENUM
    f.type_name = ".OSMPBF.Relation.MemberType"
    f.options.packed = True

    pg = of.message_type.add()
    pg.name = "PrimitiveGroup"
    f = pg.field.add()
    f.name, f.number, f.label, f.type = "nodes", 1, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.Node"
    f = pg.field.add()
    f.name, f.number, f.label, f.type = "dense", 2, f.LABEL_OPTIONAL, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.DenseNodes"
    f = pg.field.add()
    f.name, f.number, f.label, f.type = "ways", 3, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.Way"
    f = pg.field.add()
    f.name, f.number, f.label, f.type = "relations", 4, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.Relation"

    pb = of.message_type.add()
    pb.name = "PrimitiveBlock"
    f = pb.field.add()
    f.name, f.number, f.label, f.type = "stringtable", 1, f.LABEL_REQUIRED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.StringTable"
    f = pb.field.add()
    f.name, f.number, f.label, f.type = "primitivegroup", 2, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.PrimitiveGroup"
    f = pb.field.add()
    f.name, f.number, f.label, f.type = "granularity", 17, f.LABEL_OPTIONAL, f.TYPE_INT32
    f.default_value = "100"
    f = pb.field.add()
    f.name, f.number, f.label, f.type = "date_granularity", 18, f.LABEL_OPTIONAL, f.TYPE_INT32
    f.default_value = "1000"
    f = pb.field.add()
    f.name, f.number, f.label, f.type = "lat_offset", 19, f.LABEL_OPTIONAL, f.TYPE_INT64
    f.default_value = "0"
    f = pb.field.add()
    f.name, f.number, f.label, f.type = "lon_offset", 20, f.LABEL_OPTIONAL, f.TYPE_INT64
    f.default_value = "0"

    # Lightweight projection messages: let C++/upb skip unrelated fields in large blocks
    pg_rels = of.message_type.add()
    pg_rels.name = "PrimitiveGroupRelsOnly"
    f = pg_rels.field.add()
    f.name, f.number, f.label, f.type = "relations", 4, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.Relation"

    pb_rels = of.message_type.add()
    pb_rels.name = "PrimitiveBlockRelsOnly"
    f = pb_rels.field.add()
    f.name, f.number, f.label, f.type = "stringtable", 1, f.LABEL_REQUIRED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.StringTable"
    f = pb_rels.field.add()
    f.name, f.number, f.label, f.type = "primitivegroup", 2, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.PrimitiveGroupRelsOnly"

    pg_ways = of.message_type.add()
    pg_ways.name = "PrimitiveGroupWaysOnly"
    f = pg_ways.field.add()
    f.name, f.number, f.label, f.type = "ways", 3, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.Way"

    pb_ways = of.message_type.add()
    pb_ways.name = "PrimitiveBlockWaysOnly"
    f = pb_ways.field.add()
    f.name, f.number, f.label, f.type = "stringtable", 1, f.LABEL_REQUIRED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.StringTable"
    f = pb_ways.field.add()
    f.name, f.number, f.label, f.type = "primitivegroup", 2, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.PrimitiveGroupWaysOnly"

    pg_nodes = of.message_type.add()
    pg_nodes.name = "PrimitiveGroupNodesOnly"
    f = pg_nodes.field.add()
    f.name, f.number, f.label, f.type = "nodes", 1, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.Node"
    f = pg_nodes.field.add()
    f.name, f.number, f.label, f.type = "dense", 2, f.LABEL_OPTIONAL, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.DenseNodes"

    pb_nodes = of.message_type.add()
    pb_nodes.name = "PrimitiveBlockNodesOnly"
    f = pb_nodes.field.add()
    f.name, f.number, f.label, f.type = "primitivegroup", 2, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.PrimitiveGroupNodesOnly"
    f = pb_nodes.field.add()
    f.name, f.number, f.label, f.type = "granularity", 17, f.LABEL_OPTIONAL, f.TYPE_INT32
    f.default_value = "100"
    f = pb_nodes.field.add()
    f.name, f.number, f.label, f.type = "lat_offset", 19, f.LABEL_OPTIONAL, f.TYPE_INT64
    f.default_value = "0"
    f = pb_nodes.field.add()
    f.name, f.number, f.label, f.type = "lon_offset", 20, f.LABEL_OPTIONAL, f.TYPE_INT64
    f.default_value = "0"

    # Ultra-fast 1-pass filter checks (bytes fields skip decoding StringTable & Way/Relation internals)
    pg_chk = of.message_type.add()
    pg_chk.name = "PrimitiveGroupCheck"
    f = pg_chk.field.add()
    f.name, f.number, f.label, f.type = "ways", 3, f.LABEL_REPEATED, f.TYPE_BYTES
    f = pg_chk.field.add()
    f.name, f.number, f.label, f.type = "relations", 4, f.LABEL_REPEATED, f.TYPE_BYTES

    pb_chk = of.message_type.add()
    pb_chk.name = "PrimitiveBlockCheck"
    f = pb_chk.field.add()
    f.name, f.number, f.label, f.type = "primitivegroup", 2, f.LABEL_REPEATED, f.TYPE_MESSAGE
    f.type_name = ".OSMPBF.PrimitiveGroupCheck"

    pool.Add(ff)
    pool.Add(of)
    classes = message_factory.GetMessages([ff, of])
    return {
        "Blob": classes["OSMPBF.Blob"],
        "BlobHeader": classes["OSMPBF.BlobHeader"],
        "HeaderBlock": classes["OSMPBF.HeaderBlock"],
        "PrimitiveBlock": classes["OSMPBF.PrimitiveBlock"],
        "PrimitiveBlockCheck": classes["OSMPBF.PrimitiveBlockCheck"],
        "PrimitiveBlockRelsOnly": classes["OSMPBF.PrimitiveBlockRelsOnly"],
        "PrimitiveBlockWaysOnly": classes["OSMPBF.PrimitiveBlockWaysOnly"],
        "PrimitiveBlockNodesOnly": classes["OSMPBF.PrimitiveBlockNodesOnly"],
        "PrimitiveGroup": classes["OSMPBF.PrimitiveGroup"],
        "StringTable": classes["OSMPBF.StringTable"],
        "Node": classes["OSMPBF.Node"],
        "DenseNodes": classes["OSMPBF.DenseNodes"],
        "Way": classes["OSMPBF.Way"],
        "Relation": classes["OSMPBF.Relation"],
    }


PBF_CLASSES = _build_osm_protobuf_classes()


@dataclass
class OsmWayRecord:
    osm_way_id: int
    node_ids: List[int]
    tags: Dict[str, str]


@dataclass
class OsmRelationMember:
    member_type: str  # "node", "way", "relation"
    ref_id: int
    role: str


@dataclass
class OsmRelationRecord:
    osm_relation_id: int
    members: List[OsmRelationMember]
    tags: Dict[str, str]


def _decode_string_table(pb) -> List[str]:
    return [raw.decode("utf-8", errors="replace") for raw in pb.stringtable.s]


def _decode_tags(keys, vals, strings: List[str]) -> Dict[str, str]:
    tags: Dict[str, str] = {}
    n = len(strings)
    for k_idx, v_idx in zip(keys, vals):
        if k_idx < n and v_idx < n:
            tags[strings[k_idx]] = strings[v_idx]
    return tags


def iter_pbf_blobs(pbf_path: str) -> Iterator[Tuple[str, bytes]]:
    """Yield `(blob_type, decompressed_bytes)` sequentially from a `.osm.pbf` file."""
    blob_header_cls = PBF_CLASSES["BlobHeader"]
    blob_cls = PBF_CLASSES["Blob"]

    with open(pbf_path, "rb") as fh:
        while True:
            len_buf = fh.read(4)
            if not len_buf:
                break
            if len(len_buf) < 4:
                raise ValueError("Truncated BlobHeader length prefix in PBF file.")
            (header_len,) = struct.unpack("!I", len_buf)
            header_bytes = fh.read(header_len)
            if len(header_bytes) < header_len:
                raise ValueError("Truncated BlobHeader payload in PBF file.")
            bh = blob_header_cls()
            bh.ParseFromString(header_bytes)

            blob_bytes = fh.read(bh.datasize)
            if len(blob_bytes) < bh.datasize:
                raise ValueError("Truncated Blob payload in PBF file.")
            blob = blob_cls()
            blob.ParseFromString(blob_bytes)

            if blob.HasField("raw"):
                payload = blob.raw
            elif blob.HasField("zlib_data"):
                payload = zlib.decompress(blob.zlib_data)
            else:
                raise NotImplementedError("Unsupported compression format in OSM PBF blob.")

            yield bh.type, payload


def read_pbf_header(pbf_path: str) -> Dict[str, object]:
    """Read header metadata from an OSM PBF file."""
    header_cls = PBF_CLASSES["HeaderBlock"]
    for btype, payload in iter_pbf_blobs(pbf_path):
        if btype == "OSMHeader":
            hb = header_cls()
            hb.ParseFromString(payload)
            return {
                "writingprogram": hb.writingprogram,
                "source": hb.source,
                "replication_timestamp": hb.osmosis_replication_timestamp,
                "replication_sequence": hb.osmosis_replication_sequence_number,
                "required_features": list(hb.required_features),
            }
    return {}


def iter_relations(pbf_path: str) -> Iterator[OsmRelationRecord]:
    """Stream only `Relation` records (skips nodes and ways in native protobuf C layer)."""
    chk_cls = PBF_CLASSES["PrimitiveBlockCheck"]
    pb_cls = PBF_CLASSES["PrimitiveBlockRelsOnly"]
    member_type_names = {0: "node", 1: "way", 2: "relation"}

    for btype, payload in iter_pbf_blobs(pbf_path):
        if btype != "OSMData":
            continue
        chk = chk_cls()
        chk.ParseFromString(payload)
        if not any(len(grp.relations) > 0 for grp in chk.primitivegroup):
            continue

        pb = pb_cls()
        pb.ParseFromString(payload)
        strings = _decode_string_table(pb)
        for grp in pb.primitivegroup:
            for r in grp.relations:
                tags = _decode_tags(r.keys, r.vals, strings)
                members: List[OsmRelationMember] = []
                acc = 0
                for role_sid, mem_delta, mtype in zip(r.roles_sid, r.memids, r.types):
                    acc += mem_delta
                    role = strings[role_sid] if 0 <= role_sid < len(strings) else ""
                    members.append(
                        OsmRelationMember(
                            member_type=member_type_names.get(int(mtype), "way"),
                            ref_id=acc,
                            role=role,
                        )
                    )
                yield OsmRelationRecord(
                    osm_relation_id=int(r.id), members=members, tags=tags
                )


def iter_ways(pbf_path: str) -> Iterator[OsmWayRecord]:
    """Stream only `Way` records (skips nodes and relations in native protobuf C layer)."""
    chk_cls = PBF_CLASSES["PrimitiveBlockCheck"]
    pb_cls = PBF_CLASSES["PrimitiveBlockWaysOnly"]

    for btype, payload in iter_pbf_blobs(pbf_path):
        if btype != "OSMData":
            continue
        chk = chk_cls()
        chk.ParseFromString(payload)
        if not any(len(grp.ways) > 0 for grp in chk.primitivegroup):
            continue

        pb = pb_cls()
        pb.ParseFromString(payload)
        strings = _decode_string_table(pb)
        for grp in pb.primitivegroup:
            for w in grp.ways:
                tags = _decode_tags(w.keys, w.vals, strings)
                refs: List[int] = []
                acc = 0
                for delta in w.refs:
                    acc += delta
                    refs.append(acc)
                yield OsmWayRecord(osm_way_id=int(w.id), node_ids=refs, tags=tags)


def iter_ways_and_relations(
    pbf_path: str,
) -> Iterator[Tuple[str, object]]:
    """
    Stream `("way", OsmWayRecord)` and `("relation", OsmRelationRecord)` objects from PBF
    without storing nodes in memory.
    """
    pb_cls = PBF_CLASSES["PrimitiveBlock"]
    member_type_names = {0: "node", 1: "way", 2: "relation"}

    for btype, payload in iter_pbf_blobs(pbf_path):
        if btype != "OSMData":
            continue
        pb = pb_cls()
        pb.ParseFromString(payload)

        # Skip pure node blocks quickly before decoding string table
        has_ways_or_rels = any(
            len(grp.ways) > 0 or len(grp.relations) > 0 for grp in pb.primitivegroup
        )
        if not has_ways_or_rels:
            continue

        strings = _decode_string_table(pb)
        for grp in pb.primitivegroup:
            for w in grp.ways:
                tags = _decode_tags(w.keys, w.vals, strings)
                # Delta-decode node refs
                refs: List[int] = []
                acc = 0
                for delta in w.refs:
                    acc += delta
                    refs.append(acc)
                yield "way", OsmWayRecord(osm_way_id=int(w.id), node_ids=refs, tags=tags)

            for r in grp.relations:
                tags = _decode_tags(r.keys, r.vals, strings)
                members: List[OsmRelationMember] = []
                acc = 0
                for role_sid, mem_delta, mtype in zip(r.roles_sid, r.memids, r.types):
                    acc += mem_delta
                    role = strings[role_sid] if 0 <= role_sid < len(strings) else ""
                    members.append(
                        OsmRelationMember(
                            member_type=member_type_names.get(int(mtype), "way"),
                            ref_id=acc,
                            role=role,
                        )
                    )
                yield "relation", OsmRelationRecord(
                    osm_relation_id=int(r.id), members=members, tags=tags
                )


def iter_node_coordinate_batches(
    pbf_path: str,
) -> Iterator[Tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """
    Stream node batches `(node_ids_int64, lon_e7_int32, lat_e7_int32)` vectorized via NumPy.
    Converts `granularity` + `offset` so values are always scaled by `1e7` (0.0000001 deg).
    """
    pb_cls = PBF_CLASSES["PrimitiveBlockNodesOnly"]

    for btype, payload in iter_pbf_blobs(pbf_path):
        if btype != "OSMData":
            continue
        pb = pb_cls()
        pb.ParseFromString(payload)

        has_nodes = any(grp.HasField("dense") or len(grp.nodes) > 0 for grp in pb.primitivegroup)
        if not has_nodes:
            continue

        granularity = pb.granularity if pb.HasField("granularity") else 100
        lat_offset = pb.lat_offset if pb.HasField("lat_offset") else 0
        lon_offset = pb.lon_offset if pb.HasField("lon_offset") else 0

        for grp in pb.primitivegroup:
            if grp.HasField("dense"):
                d = grp.dense
                if len(d.id) == 0:
                    continue
                ids = np.cumsum(np.asarray(d.id, dtype=np.int64))
                raw_lats = np.cumsum(np.asarray(d.lat, dtype=np.int64))
                raw_lons = np.cumsum(np.asarray(d.lon, dtype=np.int64))
                if granularity == 100 and lat_offset == 0 and lon_offset == 0:
                    lat_e7 = raw_lats.astype(np.int32)
                    lon_e7 = raw_lons.astype(np.int32)
                else:
                    lat_e7 = ((lat_offset + granularity * raw_lats) // 100).astype(np.int32)
                    lon_e7 = ((lon_offset + granularity * raw_lons) // 100).astype(np.int32)
                yield ids, lon_e7, lat_e7

            if len(grp.nodes) > 0:
                ids = np.asarray([n.id for n in grp.nodes], dtype=np.int64)
                raw_lats = np.asarray([n.lat for n in grp.nodes], dtype=np.int64)
                raw_lons = np.asarray([n.lon for n in grp.nodes], dtype=np.int64)
                if granularity == 100 and lat_offset == 0 and lon_offset == 0:
                    lat_e7 = raw_lats.astype(np.int32)
                    lon_e7 = raw_lons.astype(np.int32)
                else:
                    lat_e7 = ((lat_offset + granularity * raw_lats) // 100).astype(np.int32)
                    lon_e7 = ((lon_offset + granularity * raw_lons) // 100).astype(np.int32)
                yield ids, lon_e7, lat_e7
