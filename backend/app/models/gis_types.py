"""Dialect-aware spatial column and query helpers (MySQL 8 SRID 4326 + SQLite WKT)."""

from sqlalchemy import DDL, String, event, func
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.expression import FunctionElement
from sqlalchemy.types import UserDefinedType


class _GeomFromText(FunctionElement):
    inherit_cache = True
    type = String()

    def __init__(self, expr, srid: int = 4326):
        super().__init__(expr)
        self.srid = srid


@compiles(_GeomFromText, "mysql")
def _compile_geom_from_text_mysql(element, compiler, **kw):
    arg = compiler.process(element.clauses, **kw)
    return f"ST_GeomFromText({arg}, {element.srid}, 'axis-order=long-lat')"


@compiles(_GeomFromText, "sqlite")
def _compile_geom_from_text_sqlite(element, compiler, **kw):
    return compiler.process(element.clauses, **kw)


class _GeomAsText(FunctionElement):
    inherit_cache = True
    type = String()


@compiles(_GeomAsText, "mysql")
def _compile_geom_as_text_mysql(element, compiler, **kw):
    arg = compiler.process(element.clauses, **kw)
    return f"ST_AsText({arg}, 'axis-order=long-lat')"


@compiles(_GeomAsText, "sqlite")
def _compile_geom_as_text_sqlite(element, compiler, **kw):
    return compiler.process(element.clauses, **kw)


class GeometryColumn(UserDefinedType):
    """
    Stores WKT geometries in MySQL as `GEOMETRY SRID <srid>` (with explicit
    longitude-first `axis-order=long-lat`) and in SQLite tests as `TEXT`.
    """

    cache_ok = True

    def __init__(self, geometry_type: str = "GEOMETRY", srid: int = 4326):
        self.geometry_type = geometry_type
        self.srid = srid

    def get_col_spec(self, **kw) -> str:
        return "TEXT"

    def bind_expression(self, bindvalue):
        return _GeomFromText(bindvalue, srid=self.srid)

    def column_expression(self, col):
        return _GeomAsText(col)


@compiles(GeometryColumn, "mysql")
def _compile_geometry_column_mysql(element, compiler, **kw):
    return f"{element.geometry_type} SRID {element.srid}"


@compiles(GeometryColumn, "sqlite")
def _compile_geometry_column_sqlite(element, compiler, **kw):
    return "TEXT"


def register_mysql_spatial_index(table, index_name: str, column_name: str = "geometry") -> None:
    """Attach a MySQL-only `CREATE SPATIAL INDEX` DDL hook after table creation."""
    ddl = DDL(f"CREATE SPATIAL INDEX `{index_name}` ON `{table.name}` (`{column_name}`)")
    event.listen(table, "after_create", ddl.execute_if(dialect="mysql"))


def bbox_polygon_wkt(min_lon: float, min_lat: float, max_lon: float, max_lat: float) -> str:
    """Return a closed CCW WKT POLYGON in [lon, lat] order for MySQL `axis-order=long-lat`."""
    return (
        f"POLYGON(({min_lon} {min_lat}, {max_lon} {min_lat}, "
        f"{max_lon} {max_lat}, {min_lon} {max_lat}, {min_lon} {min_lat}))"
    )


def bbox_filter_clause(
    model_cls,
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
    dialect_name: str,
):
    """
    Use MySQL's SPATIAL INDEX (`MBRIntersects`) in MySQL and indexed bounding-box columns
    in SQLite.
    """
    if dialect_name == "mysql":
        wkt = bbox_polygon_wkt(min_lon, min_lat, max_lon, max_lat)
        return func.MBRIntersects(
            model_cls.geometry,
            func.ST_GeomFromText(wkt, 4326, "axis-order=long-lat"),
        )
    return (
        (model_cls.min_lon <= max_lon)
        & (model_cls.max_lon >= min_lon)
        & (model_cls.min_lat <= max_lat)
        & (model_cls.max_lat >= min_lat)
    )
