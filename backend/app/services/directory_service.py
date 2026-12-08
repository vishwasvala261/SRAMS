"""
Replaceable Government Directory Service Architecture for SRAMS (Level 2).

Combines verified providers behind a unified normalizer and TTL cache:
1. NapixOfficialLgdProvider: Official lgdirectory.gov.in NAPIX gateway integration
   when LGD_NAPIX_BASE_URL, LGD_NAPIX_CONSUMER_KEY, and LGD_NAPIX_SECRET_KEY are set.
2. MaharashtraOfficialLgdProvider: Official Maharashtra LGD / Mahabhumi live endpoints
   (`POST http://115.124.105.220/API/GetAllDistricts` and
   `POST http://115.124.105.220/API/GetLocalBodiesOfDistrict` with form `distcode`).
3. OpenLgdDirectoryProvider: Nationwide keyless GODL LGD integration combining live
   `https://india-lgd-index-api.vercel.app/v1` endpoints (States, Districts, Blocks)
   with the official GODL LGD Urban Local Bodies index (`lgd_ulb_index.json`).
4. Separated offline fallback (`fallback_directory.py`) when upstream network calls fail.
"""

import json
import logging
import os
import re
import threading
import time
from typing import Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .fallback_directory import (
    get_fallback_blocks,
    get_fallback_districts,
    get_fallback_states,
)

logger = logging.getLogger("srams.directory")

SUPPORTED_GOVERNING_BODY_TYPES = [
    {
        "code": "MUNICIPAL_CORPORATION",
        "name": "Municipal Corporation",
        "tier": "Urban Local Body",
        "lgd_type_codes": ["4"],
    },
    {
        "code": "MUNICIPAL_COUNCIL",
        "name": "Municipal Council",
        "tier": "Urban Local Body",
        "lgd_type_codes": ["5", "6", "21", "24", "25"],
    },
    {
        "code": "NAGAR_PANCHAYAT",
        "name": "Nagar Panchayat",
        "tier": "Urban Local Body",
        "lgd_type_codes": ["7"],
    },
    {
        "code": "CANTONMENT_BOARD",
        "name": "Cantonment Board",
        "tier": "Urban Local Body",
        "lgd_type_codes": ["8"],
    },
    {
        "code": "ZILLA_PARISHAD",
        "name": "Zilla Parishad",
        "tier": "Rural Local Body",
        "lgd_type_codes": ["1"],
    },
    {
        "code": "PANCHAYAT_SAMITI",
        "name": "Panchayat Samiti",
        "tier": "Rural Local Body",
        "lgd_type_codes": ["2"],
    },
]

VALID_BODY_TYPE_CODES = {item["code"] for item in SUPPORTED_GOVERNING_BODY_TYPES}

MH_TYPE_TO_CATEGORY = {
    "M": ("MUNICIPAL_CORPORATION", "Municipal Corporation"),
    "C": ("MUNICIPAL_COUNCIL", "Municipal Council"),
    "N": ("NAGAR_PANCHAYAT", "Nagar Panchayat"),
    "B": ("CANTONMENT_BOARD", "Cantonment Board"),
}

MH_ABBREV_PATTERN = re.compile(
    r"\s*\((?:M\s*Corp\.?|M\s*Cl\.?|Np|Cb)\)\s*$", flags=re.IGNORECASE
)


def normalize_mh_local_body_name(raw_name: str, mh_type: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw_name.strip())
    base = MH_ABBREV_PATTERN.sub("", cleaned).strip()
    if base.isupper() or base.islower():
        base = base.title()
    _, suffix = MH_TYPE_TO_CATEGORY.get(mh_type, ("", ""))
    if suffix and suffix.lower() not in base.lower():
        return f"{base} {suffix}".strip()
    return base


class TTLCache:
    """Thread-safe in-memory TTL cache to prevent duplicate upstream directory calls."""

    def __init__(self, default_ttl: int = 3600):
        self._default_ttl = default_ttl
        self._store: Dict[str, Tuple[float, object]] = {}
        self._lock = threading.Lock()

    def get(self, key: str):
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: object, ttl: Optional[int] = None):
        duration = ttl if ttl is not None else self._default_ttl
        with self._lock:
            self._store[key] = (time.monotonic() + duration, value)


def _build_http_session(trust_env: bool = True) -> requests.Session:
    session = requests.Session()
    session.trust_env = trust_env
    retry = Retry(
        total=2,
        backoff_factor=0.4,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "POST"),
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(
        {
            "User-Agent": "SRAMS-LocationDirectoryService/1.0",
            "Accept": "application/json",
        }
    )
    return session


class UpstreamDirectoryError(Exception):
    """Raised when an external directory API fails or returns malformed JSON."""


class NapixOfficialLgdProvider:
    """
    Adapter for official NIC API eXchange (NAPIX) LGD endpoints.
    Activated only when server-side NAPIX credentials are provided via environment variables.
    """

    def __init__(self, base_url: str, consumer_key: str, secret_key: str, timeout: int = 8):
        self.base_url = base_url.rstrip("/")
        self.consumer_key = consumer_key
        self.secret_key = secret_key
        self.timeout = timeout
        self.session = _build_http_session()

    def _headers(self) -> Dict[str, str]:
        return {
            "client_id": self.consumer_key,
            "client_secret": self.secret_key,
        }

    def fetch_states(self) -> List[Dict[str, str]]:
        resp = self.session.get(
            f"{self.base_url}/states", headers=self._headers(), timeout=self.timeout
        )
        if not resp.ok:
            raise UpstreamDirectoryError(f"NAPIX states returned HTTP {resp.status_code}")
        payload = resp.json()
        rows = payload if isinstance(payload, list) else payload.get("data", [])
        return sorted(
            [
                {
                    "code": str(r.get("stateCode") or r.get("code")).strip(),
                    "name": str(r.get("stateNameEnglish") or r.get("name")).strip(),
                }
                for r in rows
                if (r.get("stateCode") or r.get("code"))
            ],
            key=lambda x: x["name"].lower(),
        )

    def fetch_districts(self, state_code: str) -> List[Dict[str, str]]:
        resp = self.session.get(
            f"{self.base_url}/districts",
            params={"stateCode": state_code},
            headers=self._headers(),
            timeout=self.timeout,
        )
        if not resp.ok:
            raise UpstreamDirectoryError(f"NAPIX districts returned HTTP {resp.status_code}")
        payload = resp.json()
        rows = payload if isinstance(payload, list) else payload.get("data", [])
        return sorted(
            [
                {
                    "code": str(r.get("districtCode") or r.get("code")).strip(),
                    "name": str(r.get("districtNameEnglish") or r.get("name")).strip(),
                }
                for r in rows
                if (r.get("districtCode") or r.get("code"))
            ],
            key=lambda x: x["name"].lower(),
        )


class MaharashtraOfficialLgdProvider:
    """
    Live adapter for the official Maharashtra Mahabhumi / LGD web service:
      - POST /GetAllDistricts
      - POST /GetLocalBodiesOfDistrict (application/x-www-form-urlencoded `distcode`)
    Uses direct socket session (`trust_env=False`) when HTTP proxies reject direct IP endpoints.
    """

    def __init__(self, base_url: str, timeout: int = 8):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.direct_session = _build_http_session(trust_env=False)
        self.direct_session.headers.update({"Accept": "*/*"})

    def fetch_districts(self) -> List[Dict[str, str]]:
        try:
            resp = self.direct_session.post(
                f"{self.base_url}/GetAllDistricts", data={}, timeout=self.timeout
            )
        except requests.RequestException as exc:
            raise UpstreamDirectoryError(f"Maharashtra LGD districts error: {exc}") from exc

        if not resp.ok:
            raise UpstreamDirectoryError(
                f"Maharashtra LGD GetAllDistricts returned HTTP {resp.status_code}"
            )

        rows = resp.json()
        if not isinstance(rows, list):
            raise UpstreamDirectoryError("Unexpected payload from Maharashtra GetAllDistricts")

        seen = set()
        districts = []
        for row in rows:
            code = str(row.get("districtcode", "")).strip()
            name = str(row.get("districtnameenglish", "")).strip()
            if code and name and code not in seen:
                seen.add(code)
                districts.append({"code": code, "name": name})

        return sorted(districts, key=lambda d: d["name"].lower())

    def fetch_district_bodies_grouped(
        self, district_code: str
    ) -> Dict[str, List[Dict[str, str]]]:
        try:
            resp = self.direct_session.post(
                f"{self.base_url}/GetLocalBodiesOfDistrict",
                data={"distcode": str(district_code).strip()},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise UpstreamDirectoryError(
                f"Maharashtra LGD GetLocalBodiesOfDistrict error: {exc}"
            ) from exc

        if not resp.ok:
            raise UpstreamDirectoryError(
                f"Maharashtra LGD GetLocalBodiesOfDistrict returned HTTP {resp.status_code}"
            )

        rows = resp.json()
        if not isinstance(rows, list):
            raise UpstreamDirectoryError(
                "Unexpected payload from Maharashtra GetLocalBodiesOfDistrict"
            )

        grouped: Dict[str, Dict[str, str]] = {
            cat: {} for cat, _ in MH_TYPE_TO_CATEGORY.values()
        }

        for row in rows:
            mh_type = str(row.get("localbodytype", "")).strip().upper()
            if mh_type not in MH_TYPE_TO_CATEGORY:
                continue
            code = str(row.get("villagecode", "")).strip()
            raw_name = str(row.get("localbodynameenglish", "")).strip()
            if not code or not raw_name:
                continue
            category, _ = MH_TYPE_TO_CATEGORY[mh_type]
            grouped[category][code] = normalize_mh_local_body_name(raw_name, mh_type)

        return {
            cat: sorted(
                [{"code": c, "name": n} for c, n in items_dict.items()],
                key=lambda x: x["name"].lower(),
            )
            for cat, items_dict in grouped.items()
        }


class OpenLgdDirectoryProvider:
    """
    Nationwide keyless LGD provider using:
    - Live India LGD Index API (`https://india-lgd-index-api.vercel.app/v1`) for
      official LGD States, Districts, and Rural Development Blocks across all 36 States/UTs.
    - Official GODL LGD Urban Local Bodies index (`backend/data/lgd_ulb_index.json`)
      for nationwide Urban Local Bodies.
    """

    def __init__(self, base_url: str, ulb_index_path: str, timeout: int = 8):
        self.base_url = base_url.rstrip("/")
        self.ulb_index_path = ulb_index_path
        self.timeout = timeout
        self.session = _build_http_session()
        self._ulb_by_district: Dict[str, Dict[str, List[Dict[str, str]]]] = {}
        self._load_ulb_index()

    def _load_ulb_index(self):
        if not os.path.exists(self.ulb_index_path):
            logger.warning("LGD ULB index file not found at %s", self.ulb_index_path)
            return
        with open(self.ulb_index_path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        self._ulb_by_district = payload.get("by_district", {})

    def fetch_states(self) -> List[Dict[str, str]]:
        try:
            resp = self.session.get(f"{self.base_url}/states", timeout=self.timeout)
        except requests.RequestException as exc:
            raise UpstreamDirectoryError(f"Failed to connect to LGD states endpoint: {exc}") from exc

        if not resp.ok:
            raise UpstreamDirectoryError(f"LGD states endpoint returned HTTP {resp.status_code}")

        body = resp.json()
        rows = body.get("data") if isinstance(body, dict) else body
        if not isinstance(rows, list):
            raise UpstreamDirectoryError("Unexpected response shape from LGD states endpoint")

        states = []
        for row in rows:
            code = str(row.get("code", "")).strip()
            name = str(row.get("name", "")).strip()
            if code and name:
                states.append({"code": code, "name": name})

        return sorted(states, key=lambda s: s["name"].lower())

    def fetch_districts(self, state_code: str) -> List[Dict[str, str]]:
        try:
            resp = self.session.get(
                f"{self.base_url}/districts",
                params={"state": str(state_code).strip()},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise UpstreamDirectoryError(
                f"Failed to connect to LGD districts endpoint: {exc}"
            ) from exc

        if not resp.ok:
            raise UpstreamDirectoryError(f"LGD districts endpoint returned HTTP {resp.status_code}")

        body = resp.json()
        rows = body.get("data") if isinstance(body, dict) else body
        if not isinstance(rows, list):
            raise UpstreamDirectoryError("Unexpected response shape from LGD districts endpoint")

        districts = []
        for row in rows:
            code = str(row.get("code", "")).strip()
            name = str(row.get("name", "")).strip()
            if code and name:
                districts.append({"code": code, "name": name})

        return sorted(districts, key=lambda d: d["name"].lower())

    def fetch_blocks(self, district_code: str) -> List[Dict[str, str]]:
        try:
            resp = self.session.get(
                f"{self.base_url}/blocks",
                params={"district": str(district_code).strip()},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise UpstreamDirectoryError(f"Failed to connect to LGD blocks endpoint: {exc}") from exc

        if not resp.ok:
            raise UpstreamDirectoryError(f"LGD blocks endpoint returned HTTP {resp.status_code}")

        body = resp.json()
        rows = body.get("data") if isinstance(body, dict) else body
        if not isinstance(rows, list):
            raise UpstreamDirectoryError("Unexpected response shape from LGD blocks endpoint")

        blocks = []
        for row in rows:
            code = str(row.get("code", "")).strip()
            name = str(row.get("name", "")).strip()
            if code and name:
                blocks.append({"code": code, "name": name})

        return sorted(blocks, key=lambda b: b["name"].lower())

    def get_urban_local_bodies(self, district_code: str, category: str) -> List[Dict[str, str]]:
        district_entry = self._ulb_by_district.get(str(district_code).strip(), {})
        records = district_entry.get(category, [])
        return [{"code": r["code"], "name": r["name"]} for r in records]


class LocationDirectoryService:
    """
    Facade managing provider selection, in-memory TTL caching, and explicit offline fallback.
    """

    def __init__(self):
        ttl = int(os.environ.get("LGD_CACHE_TTL_SECONDS", "3600"))
        timeout = int(os.environ.get("LGD_HTTP_TIMEOUT_SECONDS", "8"))
        self.cache = TTLCache(default_ttl=ttl)

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ulb_index_path = os.path.join(base_dir, "data", "lgd_ulb_index.json")

        index_api_url = os.environ.get(
            "LGD_INDEX_API_BASE_URL", "https://india-lgd-index-api.vercel.app/v1"
        )
        self.open_provider = OpenLgdDirectoryProvider(
            base_url=index_api_url,
            ulb_index_path=ulb_index_path,
            timeout=timeout,
        )

        mh_api_url = os.environ.get(
            "MAHARASHTRA_LGD_API_BASE_URL", "http://115.124.105.220/API"
        )
        self.mh_provider = MaharashtraOfficialLgdProvider(
            base_url=mh_api_url,
            timeout=timeout,
        )

        napix_url = os.environ.get("LGD_NAPIX_BASE_URL", "").strip()
        napix_key = os.environ.get("LGD_NAPIX_CONSUMER_KEY", "").strip()
        napix_secret = os.environ.get("LGD_NAPIX_SECRET_KEY", "").strip()
        self.napix_provider = (
            NapixOfficialLgdProvider(napix_url, napix_key, napix_secret, timeout=timeout)
            if (napix_url and napix_key and napix_secret)
            else None
        )

    def get_body_types(self) -> Dict[str, object]:
        items = [
            {"code": t["code"], "name": t["name"], "tier": t["tier"]}
            for t in SUPPORTED_GOVERNING_BODY_TYPES
        ]
        return {"items": items, "meta": {"source": "lgd_schema", "cached": True}}

    def get_states(self) -> Dict[str, object]:
        cache_key = "states:all"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return {"items": cached, "meta": {"source": "live", "cached": True}}

        provider = self.napix_provider or self.open_provider
        try:
            states = provider.fetch_states()
            self.cache.set(cache_key, states)
            return {"items": states, "meta": {"source": "live", "cached": False}}
        except Exception as exc:
            logger.warning("Upstream state lookup failed, activating development fallback: %s", exc)
            fallback = get_fallback_states()
            return {"items": fallback, "meta": {"source": "fallback", "cached": False}}

    def get_districts(self, state_id: str) -> Dict[str, object]:
        clean_state = str(state_id).strip()
        cache_key = f"districts:{clean_state}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return {"items": cached, "meta": {"source": "live", "cached": True}}

        # For Maharashtra (LGD State Code 27), prefer official Maharashtra LGD API first
        if clean_state == "27" and not self.napix_provider:
            try:
                mh_districts = self.mh_provider.fetch_districts()
                if mh_districts:
                    self.cache.set(cache_key, mh_districts)
                    return {
                        "items": mh_districts,
                        "meta": {"source": "live_maharashtra_lgd", "cached": False},
                    }
            except Exception as exc:
                logger.info(
                    "Maharashtra LGD districts unavailable (%s); falling back to national LGD Index API",
                    exc,
                )

        provider = self.napix_provider or self.open_provider
        try:
            districts = provider.fetch_districts(clean_state)
            self.cache.set(cache_key, districts)
            return {"items": districts, "meta": {"source": "live", "cached": False}}
        except Exception as exc:
            logger.warning(
                "Upstream district lookup failed for state=%s, activating development fallback: %s",
                clean_state,
                exc,
            )
            fallback = get_fallback_districts(clean_state)
            return {"items": fallback, "meta": {"source": "fallback", "cached": False}}

    def _resolve_district_name(self, state_id: Optional[str], district_id: str) -> str:
        clean_dist = str(district_id).strip()
        if state_id:
            dist_res = self.get_districts(state_id)
            for item in dist_res["items"]:
                if item["code"] == clean_dist:
                    return item["name"]
        return f"District {clean_dist}"

    def _get_blocks_cached(self, district_id: str) -> Tuple[List[Dict[str, str]], str, bool]:
        clean_dist = str(district_id).strip()
        cache_key = f"blocks:{clean_dist}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached, "live", True

        try:
            blocks = self.open_provider.fetch_blocks(clean_dist)
            self.cache.set(cache_key, blocks)
            return blocks, "live", False
        except Exception as exc:
            logger.warning(
                "Upstream blocks lookup failed for district=%s, activating fallback: %s",
                clean_dist,
                exc,
            )
            return get_fallback_blocks(clean_dist), "fallback", False

    def _get_maharashtra_ulbs_cached(
        self, district_id: str
    ) -> Optional[Tuple[Dict[str, List[Dict[str, str]]], bool]]:
        clean_dist = str(district_id).strip()
        cache_key = f"mh_ulbs:{clean_dist}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached, True

        try:
            grouped = self.mh_provider.fetch_district_bodies_grouped(clean_dist)
            self.cache.set(cache_key, grouped)
            return grouped, False
        except Exception as exc:
            logger.info(
                "Maharashtra LGD GetLocalBodiesOfDistrict unavailable for %s (%s); using national GODL LGD ULB index",
                clean_dist,
                exc,
            )
            return None

    def get_governing_bodies(
        self, district_id: str, body_type: str, state_id: Optional[str] = None
    ) -> Dict[str, object]:
        clean_dist = str(district_id).strip()
        clean_type = str(body_type).strip().upper()
        clean_state = str(state_id).strip() if state_id else ""

        if clean_type not in VALID_BODY_TYPE_CODES:
            raise ValueError(f"Unsupported governing body type: {body_type}")

        if clean_type in {
            "MUNICIPAL_CORPORATION",
            "MUNICIPAL_COUNCIL",
            "NAGAR_PANCHAYAT",
            "CANTONMENT_BOARD",
        }:
            # For Maharashtra (state_id == 27), query live Official Maharashtra LGD endpoint first
            if clean_state == "27":
                mh_res = self._get_maharashtra_ulbs_cached(clean_dist)
                if mh_res is not None:
                    grouped, is_cached = mh_res
                    return {
                        "items": grouped.get(clean_type, []),
                        "meta": {"source": "live_maharashtra_lgd", "cached": is_cached},
                    }

            items = self.open_provider.get_urban_local_bodies(clean_dist, clean_type)
            return {"items": items, "meta": {"source": "lgd_ulb_index", "cached": True}}

        blocks, source, is_cached = self._get_blocks_cached(clean_dist)

        if clean_type == "PANCHAYAT_SAMITI":
            items = []
            for blk in blocks:
                raw_name = blk["name"]
                label = (
                    raw_name
                    if "panchayat" in raw_name.lower() or "samiti" in raw_name.lower()
                    else f"{raw_name} Panchayat Samiti"
                )
                items.append({"code": blk["code"], "name": label})
            return {"items": items, "meta": {"source": source, "cached": is_cached}}

        if clean_type == "ZILLA_PARISHAD":
            if not blocks:
                return {"items": [], "meta": {"source": source, "cached": is_cached}}
            district_name = self._resolve_district_name(state_id, clean_dist)
            return {
                "items": [
                    {
                        "code": f"ZP-{clean_dist}",
                        "name": f"{district_name} Zilla Parishad",
                    }
                ],
                "meta": {"source": source, "cached": is_cached},
            }

        return {"items": [], "meta": {"source": "live", "cached": True}}
