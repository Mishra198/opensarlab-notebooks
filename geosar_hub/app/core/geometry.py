"""ROI handling: the dashboard sends GeoJSON, the data APIs want WKT."""

from shapely.geometry import shape
from shapely.validation import explain_validity

MAX_ROI_AREA_DEG2 = 25.0  # ~5x5 degrees; keeps searches and downloads sane


def geojson_to_wkt(geojson_geometry: dict) -> str:
    geom = shape(geojson_geometry)
    if geom.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError(f"ROI must be a polygon, got {geom.geom_type}")
    if not geom.is_valid:
        raise ValueError(f"Invalid ROI geometry: {explain_validity(geom)}")
    if geom.area > MAX_ROI_AREA_DEG2:
        raise ValueError(
            f"ROI is too large ({geom.area:.1f} sq. degrees). "
            f"Draw an area under {MAX_ROI_AREA_DEG2} sq. degrees.")
    return geom.wkt


def bounds(geojson_geometry: dict) -> tuple[float, float, float, float]:
    """(min_lon, min_lat, max_lon, max_lat)"""
    return shape(geojson_geometry).bounds
