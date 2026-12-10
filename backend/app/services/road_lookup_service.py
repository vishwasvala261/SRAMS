"""
Road Management / GIS Lookup Adapter (isolated external boundary).

Queries the configured SRAMS Road Management / GIS endpoint when integrated.
When the external GIS service is unavailable, unconfigured, or a road is not found,
returns a clean fallback payload without fabricating road records.
"""

import json
import logging
from typing import Dict
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from ..utils.validators import normalize_road_id

logger = logging.getLogger("srams.road_lookup")


class RoadLookupService:
    def __init__(self, api_base_url: str = "", timeout_seconds: float = 3.0):
        self._api_base_url = (api_base_url or "").strip().rstrip("/")
        self._timeout = timeout_seconds

    @property
    def is_configured(self) -> bool:
        return bool(self._api_base_url)

    def lookup_road(self, raw_road_id: str) -> Dict[str, object]:
        road_id = normalize_road_id(raw_road_id)
        if not road_id:
            return {
                "available": self.is_configured,
                "found": False,
                "road_id": "",
                "location": "",
                "source": "manual",
                "message": "Enter a Road ID to check location details.",
            }

        if not self.is_configured:
            return {
                "available": False,
                "found": False,
                "road_id": road_id,
                "location": "",
                "source": "manual",
                "message": "Automatic location lookup is not connected. Please enter the location manually.",
            }

        target_url = f"{self._api_base_url}/{quote(road_id, safe='')}"
        try:
            req = Request(target_url, headers={"Accept": "application/json"}, method="GET")
            with urlopen(req, timeout=self._timeout) as resp:
                if getattr(resp, "status", 200) != 200:
                    raise URLError(f"Unexpected status {getattr(resp, 'status', 0)}")
                payload = json.loads(resp.read().decode("utf-8"))
        except Exception:
            logger.info("Road GIS lookup did not resolve for road_id=%s; using manual fallback", road_id)
            return {
                "available": False,
                "found": False,
                "road_id": road_id,
                "location": "",
                "source": "manual",
                "message": "Unable to retrieve road location automatically. Please enter the location manually.",
            }

        road_data = payload.get("road") if isinstance(payload, dict) and isinstance(payload.get("road"), dict) else payload
        location = ""
        if isinstance(road_data, dict):
            location = str(
                road_data.get("location")
                or road_data.get("road_location")
                or road_data.get("address")
                or ""
            ).strip()

        if not location:
            return {
                "available": True,
                "found": False,
                "road_id": road_id,
                "location": "",
                "source": "manual",
                "message": "Road location was not found for this Road ID. Please enter the location manually.",
            }

        return {
            "available": True,
            "found": True,
            "road_id": road_id,
            "location": location[:255],
            "source": "gis",
            "message": "Location retrieved. Review and adjust if needed.",
        }
