"""
Deterministic geographic partition grid over India's land extent.

Builds ordered rectangular grid cells intersecting verified Indian State/UT geometries
in `admin_regions` (falling back to `INDIA_BBOX` only when no boundaries exist in tests)
and supports deterministic 2x2 quad-subdivision when a dense metro cell hits API timeouts.
"""

from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Sequence, Tuple

from shapely import wkt as shapely_wkt
from shapely.geometry import box
from shapely.ops import unary_union
from sqlalchemy import inspect as sa_inspect, select

from ..constants import INDIA_BBOX
from ...models.gis import AdminRegion


@dataclass(frozen=True)
class GridCell:
    cell_id: str
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float
    depth: int = 0
    parent_cell_id: Optional[str] = None
    state_hint: Optional[str] = None

    @property
    def aoi_bbox(self) -> List[float]:
        return [
            round(float(self.min_lon), 6),
            round(float(self.min_lat), 6),
            round(float(self.max_lon), 6),
            round(float(self.max_lat), 6),
        ]

    @property
    def span_deg(self) -> float:
        return round(float(self.max_lon - self.min_lon), 6)

    def subdivide(self) -> List["GridCell"]:
        """Split this cell into 4 deterministic quadrants for adaptive retry on API 504/size limits."""
        mid_lon = round((self.min_lon + self.max_lon) * 0.5, 6)
        mid_lat = round((self.min_lat + self.max_lat) * 0.5, 6)
        next_depth = self.depth + 1
        quads = [
            ("sw", self.min_lon, self.min_lat, mid_lon, mid_lat),
            ("se", mid_lon, self.min_lat, self.max_lon, mid_lat),
            ("nw", self.min_lon, mid_lat, mid_lon, self.max_lat),
            ("ne", mid_lon, mid_lat, self.max_lon, self.max_lat),
        ]
        return [
            GridCell(
                cell_id=f"{self.cell_id}_{suffix}",
                min_lon=round(x0, 6),
                min_lat=round(y0, 6),
                max_lon=round(x1, 6),
                max_lat=round(y1, 6),
                depth=next_depth,
                parent_cell_id=self.cell_id,
                state_hint=self.state_hint,
            )
            for suffix, x0, y0, x1, y1 in quads
        ]

    def to_dict(self) -> Dict[str, object]:
        return {
            "cell_id": self.cell_id,
            "min_lon": self.min_lon,
            "min_lat": self.min_lat,
            "max_lon": self.max_lon,
            "max_lat": self.max_lat,
            "depth": self.depth,
            "parent_cell_id": self.parent_cell_id,
            "state_hint": self.state_hint,
        }


def build_grid_for_bbox(
    bbox: Tuple[float, float, float, float],
    *,
    step_deg: float = 0.5,
    land_mask=None,
    state_polys: Optional[Sequence[Tuple[str, object]]] = None,
) -> List[GridCell]:
    """Generate deterministic `(min_lon, min_lat, max_lon, max_lat)` cells over `bbox`."""
    if step_deg <= 0 or step_deg > 5.0:
        raise ValueError("step_deg must be between 0 (exclusive) and 5.0.")

    min_lon, min_lat, max_lon, max_lat = bbox
    start_x = math.floor(min_lon / step_deg) * step_deg
    start_y = math.floor(min_lat / step_deg) * step_deg

    cells: List[GridCell] = []
    lat = start_y
    row_idx = 0
    while lat < max_lat - 1e-9:
        y0 = round(lat, 6)
        y1 = round(min(lat + step_deg, max_lat), 6)
        lon = start_x
        col_idx = 0
        while lon < max_lon - 1e-9:
            x0 = round(lon, 6)
            x1 = round(min(lon + step_deg, max_lon), 6)
            cell_box = box(x0, y0, x1, y1)
            if land_mask is None or land_mask.intersects(cell_box):
                hint_names: List[str] = []
                if state_polys:
                    for sname, sgeom in state_polys:
                        if sgeom.intersects(cell_box):
                            hint_names.append(sname)
                cell_id = f"r{row_idx:03d}_c{col_idx:03d}_lat{y0:.2f}_lon{x0:.2f}"
                cells.append(
                    GridCell(
                        cell_id=cell_id,
                        min_lon=x0,
                        min_lat=y0,
                        max_lon=x1,
                        max_lat=y1,
                        depth=0,
                        parent_cell_id=None,
                        state_hint=", ".join(hint_names[:3])[:128] if hint_names else None,
                    )
                )
            lon += step_deg
            col_idx += 1
        lat += step_deg
        row_idx += 1
    return cells


def build_india_grid(
    database=None,
    *,
    step_deg: float = 0.5,
) -> List[GridCell]:
    """
    Build a deterministic grid intersecting all Indian States & Union Territories in `admin_regions`.
    Falls back cleanly to `INDIA_BBOX` only if `admin_regions` is unavailable/empty.
    """
    state_polys: List[Tuple[str, object]] = []
    land_mask = None
    bbox = INDIA_BBOX

    if database is not None and database.is_configured:
        with database.session() as session:
            if sa_inspect(session.get_bind()).has_table("admin_regions"):
                rows = session.execute(
                    select(AdminRegion.name, AdminRegion.geometry).where(
                        AdminRegion.region_type.in_(("state", "union_territory"))
                    )
                ).all()
            else:
                rows = []
        for name, geom_wkt in rows:
            try:
                geom = shapely_wkt.loads(geom_wkt)
                if not geom.is_empty:
                    state_polys.append((str(name), geom))
            except Exception:
                continue
        if state_polys:
            land_mask = unary_union([g for _, g in state_polys])
            bbox = land_mask.bounds

    return build_grid_for_bbox(
        bbox,
        step_deg=step_deg,
        land_mask=land_mask,
        state_polys=state_polys,
    )
