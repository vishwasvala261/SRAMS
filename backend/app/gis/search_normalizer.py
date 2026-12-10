"""
OSM road metadata preservation, highway ref normalization, and search query expansion.

Strictly preserves authentic OSM source tags (never fabricates road assignments) while
normalizing spacing, dashes, abbreviations, multilingual text, and highway reference codes
(`NH 48` <-> `NH48`, `SH 60` <-> `SH60`, `NH60;65` -> `NH60` + `NH65`).
"""

import json
import re
import unicodedata
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

METADATA_TAG_KEYS: Tuple[str, ...] = (
    "highway",
    "name",
    "name:en",
    "name:mr",
    "name:gu",
    "official_name",
    "alt_name",
    "alt_name:en",
    "alt_name:mr",
    "alt_name:gu",
    "short_name",
    "loc_name",
    "old_name",
    "ref",
    "ref:old",
    "int_ref",
    "surface",
    "smoothness",
    "width",
    "lanes",
    "maxspeed",
    "oneway",
    "access",
    "bridge",
    "tunnel",
    "layer",
    "service",
)

SEARCHABLE_TAG_KEYS: Tuple[str, ...] = (
    "name",
    "name:en",
    "name:mr",
    "name:gu",
    "official_name",
    "alt_name",
    "alt_name:en",
    "alt_name:mr",
    "alt_name:gu",
    "short_name",
    "loc_name",
    "old_name",
    "ref",
    "ref:old",
    "int_ref",
)

_HIGHWAY_CODE_RE = re.compile(
    r"^(NH|SH|AH|MSH|MDR|ODR|VH)\s*[-./]?\s*([0-9]+[A-Z]*)$",
    flags=re.IGNORECASE,
)
_INLINE_HIGHWAY_RE = re.compile(
    r"\b(nh|sh|ah|msh|mdr|odr|vh)\s*[-./]?\s*([0-9]+[a-z]*)\b",
    flags=re.IGNORECASE,
)
_DASHES_RE = re.compile(r"[\u2010-\u2015\u2212\-_/]+")
_PUNCT_RE = re.compile(r"[()\[\]{},;:\"'`’‘“”|]+")
_DOT_INITIAL_RE = re.compile(r"\b([A-Za-z])\.([A-Za-z])\.?(?=\s|$)")

# Strictly Indian/Pune naming conventions for QUERY expansion (never written as fake DB tags).
_QUERY_PHRASE_EQUIVALENTS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("fc road", ("fc road", "f c road", "ferguson college road", "fergusson college road", "ferguson college", "fergusson college")),
    ("fc", ("fc road", "ferguson college", "fergusson college")),
    ("fergusson", ("fergusson", "ferguson", "fc road")),
    ("ferguson", ("ferguson", "fergusson", "fc road")),
    ("jm road", ("jm road", "j m road", "jangli maharaj road", "jangli maharaj path", "jangli maharaj")),
    ("jm", ("jm road", "jangli maharaj")),
    ("mg road", ("mg road", "m g road", "mahatma gandhi road", "mahatma gandhi marg", "mahatma gandhi")),
    ("mg", ("mg road", "mahatma gandhi")),
    ("mahatma gandhi", ("mahatma gandhi", "mg road")),
    ("jangli maharaj", ("jangli maharaj", "jm road")),
    ("singhagad", ("singhagad", "sinhagad")),
    ("sinhagad", ("sinhagad", "singhagad")),
)

_ROAD_SUFFIX_SWAPS: Dict[str, Tuple[str, ...]] = {
    "road": ("road", "rd", "marg", "path", "rasta"),
    "rd": ("road", "rd", "marg", "path"),
    "marg": ("marg", "road", "path", "rasta"),
    "path": ("path", "road", "marg"),
    "rasta": ("rasta", "road", "marg"),
}


def normalize_text(value: Optional[str]) -> str:
    """Normalize punctuation, dots, dashes, and whitespace while keeping Unicode letters intact."""
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).strip()
    if not text:
        return ""
    # Fold initials like F.C. / M.G. / J.M. -> FC / MG / JM before dot removal
    text = _DOT_INITIAL_RE.sub(r"\1\2", text)
    text = text.replace(".", " ")
    text = _DASHES_RE.sub(" ", text)
    text = _PUNCT_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text


def collapse_alnum(value: Optional[str]) -> str:
    """Collapse spaces/punctuation inside normalized query/ref strings for exact token matching."""
    norm = normalize_text(value)
    return re.sub(r"\s+", "", norm)


def expand_ref_tokens(*raw_refs: Optional[str]) -> List[str]:
    """
    Expand semicolon/comma/slash-delimited OSM highway refs into canonical searchable forms.

    Example: `'NH60;65'` -> `['NH60', 'NH 60', 'NH-60', 'NH65', 'NH 65', 'NH-65']`.
    """
    seen = set()
    ordered: List[str] = []

    def _add(tok: str) -> None:
        cleaned = tok.strip().upper()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)

    for raw in raw_refs:
        if not raw:
            continue
        last_prefix: Optional[str] = None
        for part in re.split(r"[;,/]+", str(raw)):
            piece = part.strip()
            if not piece:
                continue
            m = _HIGHWAY_CODE_RE.match(piece)
            if m:
                prefix = m.group(1).upper()
                num = m.group(2).upper()
                last_prefix = prefix
                _add(f"{prefix}{num}")
                _add(f"{prefix} {num}")
                _add(f"{prefix}-{num}")
                continue
            if re.match(r"^[0-9]+[A-Za-z]*$", piece) and last_prefix:
                num = piece.upper()
                _add(f"{last_prefix}{num}")
                _add(f"{last_prefix} {num}")
                _add(f"{last_prefix}-{num}")
                _add(num)
                continue
            _add(piece)
            norm = normalize_text(piece).upper()
            if norm:
                _add(norm)
    return ordered


def _dedupe_non_empty(values: Iterable[Optional[str]]) -> List[str]:
    seen = set()
    out: List[str] = []
    for val in values:
        if not val:
            continue
        text = str(val).strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out


def build_way_metadata_fields(tags: Dict[str, str]) -> Optional[Dict[str, object]]:
    """
    Build normalized, searchable metadata columns from authentic OSM way tags.
    Returns `None` when a way carries none of `SEARCHABLE_TAG_KEYS`.
    """
    if not tags:
        return None
    if not any(str(tags.get(k, "")).strip() for k in SEARCHABLE_TAG_KEYS):
        return None

    def _clip(key: str, max_len: int) -> Optional[str]:
        raw = tags.get(key)
        if raw is None:
            return None
        val = str(raw).strip()
        return val[:max_len] if val else None

    name = _clip("name", 255)
    name_en = _clip("name:en", 255)
    name_mr = _clip("name:mr", 255)
    name_gu = _clip("name:gu", 255)
    official_name = _clip("official_name", 255)
    alt_name = _clip("alt_name", 255)
    alt_name_en = _clip("alt_name:en", 255)
    alt_name_mr = _clip("alt_name:mr", 255)
    alt_name_gu = _clip("alt_name:gu", 255)
    short_name = _clip("short_name", 255)
    loc_name = _clip("loc_name", 255)
    old_name = _clip("old_name", 255)
    raw_ref = _clip("ref", 128)
    ref_old = _clip("ref:old", 128)
    int_ref = _clip("int_ref", 128)

    ref_tokens = expand_ref_tokens(raw_ref, ref_old, int_ref)
    normalized_refs = " ".join(ref_tokens)[:255] if ref_tokens else None

    raw_names = _dedupe_non_empty(
        [
            name,
            name_en,
            name_mr,
            name_gu,
            official_name,
            alt_name,
            alt_name_en,
            alt_name_mr,
            alt_name_gu,
            short_name,
            loc_name,
            old_name,
        ]
    )
    norm_alias_parts = _dedupe_non_empty(
        [normalize_text(n) for n in raw_names]
        + [normalize_text(r) for r in ref_tokens]
        + [n for n in (name_mr, alt_name_mr, name_gu, alt_name_gu) if n]
    )
    normalized_aliases = " | ".join(norm_alias_parts) if norm_alias_parts else None

    compact_variants = []
    for n in raw_names:
        # Preserve ASCII folded + spaced variants (plus compact highway tokens inside text)
        norm = normalize_text(n)
        if norm:
            compact_variants.append(norm)
        for m in _INLINE_HIGHWAY_RE.finditer(n):
            compact_variants.append(f"{m.group(1).lower()}{m.group(2).lower()}")
            compact_variants.append(f"{m.group(1).lower()} {m.group(2).lower()}")

    search_terms = _dedupe_non_empty(
        raw_names
        + [raw_ref, ref_old, int_ref]
        + ref_tokens
        + [r.lower() for r in ref_tokens]
        + compact_variants
    )
    search_text = " | ".join(search_terms)

    extra_tags = {
        k: str(tags[k]).strip()
        for k in SEARCHABLE_TAG_KEYS
        if k in tags and str(tags[k]).strip()
    }
    extra_tags_json = json.dumps(extra_tags, ensure_ascii=False, sort_keys=True) if extra_tags else None

    return {
        "name": name,
        "name_en": name_en,
        "name_mr": name_mr,
        "official_name": official_name,
        "alt_name": alt_name or alt_name_en,
        "alt_name_mr": alt_name_mr,
        "short_name": short_name,
        "loc_name": loc_name,
        "old_name": old_name,
        "raw_ref": raw_ref,
        "ref_old": ref_old,
        "int_ref": int_ref,
        "normalized_refs": normalized_refs,
        "normalized_aliases": normalized_aliases,
        "search_text": search_text,
        "extra_tags_json": extra_tags_json,
    }


_GENERIC_ROAD_SUBJECTS = frozenset(
    {
        "road",
        "roads",
        "highway",
        "highways",
        "street",
        "streets",
        "corridor",
        "corridors",
        "all roads",
        "all highways",
    }
)
_LOCATION_PREPOSITION_RE = re.compile(
    r"^\s*(?P<road>.+?)\s+(?:in|near|at)\s+(?P<location>[a-zA-Z0-9][a-zA-Z0-9\s,.\-()/&]*?)\s*$",
    re.IGNORECASE,
)


def extract_location_qualifier(raw_query: str) -> Tuple[str, Optional[str]]:
    """
    Split explicit geographic qualifiers from a search query while leaving hyphenated
    corridor names (e.g. "Mumbai-Pune Expressway", "Bengaluru-Mysuru Highway") intact.

    Examples:
        "MG Road, Bengaluru" -> ("MG Road", "Bengaluru")
        "Roads in Delhi" -> ("", "Delhi")
        "NH 48 in Karnataka" -> ("NH 48", "Karnataka")
        "Mumbai-Pune Expressway" -> ("Mumbai-Pune Expressway", None)
    """
    raw = re.sub(r"\s+", " ", str(raw_query or "").strip())
    if not raw:
        return "", None

    if "," in raw:
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if len(parts) >= 2:
            road_part = parts[0]
            location_part = ", ".join(parts[1:])
            if road_part.lower() in _GENERIC_ROAD_SUBJECTS:
                return "", location_part
            return road_part, location_part

    prep_match = _LOCATION_PREPOSITION_RE.match(raw)
    if prep_match:
        road_part = prep_match.group("road").strip()
        location_part = prep_match.group("location").strip(" ,.-")
        if location_part and len(location_part) >= 2:
            if road_part.lower() in _GENERIC_ROAD_SUBJECTS:
                return "", location_part
            if len(road_part) >= 2:
                return road_part, location_part

    return raw, None


def parse_query_intent(raw_query: str) -> Dict[str, object]:
    """
    Build normalized query tokens, highway ref variants, explicit location qualifiers,
    and safe abbreviation alternatives for SQL candidate lookup and corridor ranking.
    """
    raw = str(raw_query or "").strip()
    road_raw, location_query = extract_location_qualifier(raw)
    is_location_only_query = bool(location_query and not road_raw)

    target_raw = road_raw if road_raw else ("" if is_location_only_query else raw)
    norm = normalize_text(target_raw)
    compact = re.sub(r"\s+", "", norm)
    full_norm = normalize_text(raw)

    ref_variants: List[str] = []
    is_ref_query = False
    for pat_text in (target_raw, norm):
        if not pat_text:
            continue
        for m in _INLINE_HIGHWAY_RE.finditer(pat_text):
            is_ref_query = True
            p, num = m.group(1).lower(), m.group(2).lower()
            for cand in (f"{p}{num}", f"{p} {num}", f"{p}-{num}"):
                if cand not in ref_variants:
                    ref_variants.append(cand)

    # Also match standalone bare highway code like "NH48" without word boundaries around sub-parts
    strict_m = _HIGHWAY_CODE_RE.match(target_raw) if target_raw else None
    if strict_m:
        is_ref_query = True
        p, num = strict_m.group(1).lower(), strict_m.group(2).lower()
        for cand in (f"{p}{num}", f"{p} {num}", f"{p}-{num}"):
            if cand not in ref_variants:
                ref_variants.append(cand)

    name_variants: List[str] = []
    if norm:
        name_variants.append(norm)
    if target_raw and target_raw.lower() not in name_variants:
        name_variants.append(target_raw.lower())

    for trigger, expansions in _QUERY_PHRASE_EQUIVALENTS:
        if trigger == norm or (len(trigger) >= 4 and trigger in norm):
            for exp in expansions:
                if exp not in name_variants:
                    name_variants.append(exp)

    # Suffix normalization (e.g. "Karve Rd" -> "karve road", "Tilak Road" -> "tilak marg")
    words = norm.split()
    if len(words) >= 2 and words[-1] in _ROAD_SUFFIX_SWAPS:
        stem = " ".join(words[:-1])
        if stem not in name_variants and len(stem) >= 3:
            name_variants.append(stem)
        for swap in _ROAD_SUFFIX_SWAPS[words[-1]]:
            cand = f"{stem} {swap}"
            if cand not in name_variants:
                name_variants.append(cand)

    # Merge ref_variants into all_like_terms while keeping exact ref variants separated for scoring
    all_terms = _dedupe_non_empty(list(name_variants) + list(ref_variants))
    tokens = [t for t in words if len(t) >= 2]
    return {
        "raw": raw,
        "road_query": target_raw,
        "location_query": location_query,
        "is_location_only_query": is_location_only_query,
        "full_norm": full_norm,
        "norm": norm,
        "compact": compact,
        "is_ref_query": is_ref_query,
        "ref_variants": ref_variants,
        "name_variants": name_variants,
        "all_terms": all_terms,
        "tokens": tokens,
    }
