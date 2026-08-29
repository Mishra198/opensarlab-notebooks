import pytest

from app.core.geometry import geojson_to_wkt

SQUARE = {"type": "Polygon", "coordinates": [[
    [-122.6, 37.6], [-122.2, 37.6], [-122.2, 37.9], [-122.6, 37.9], [-122.6, 37.6]]]}


def test_polygon_roundtrip():
    wkt = geojson_to_wkt(SQUARE)
    assert wkt.startswith("POLYGON")
    assert "-122.6" in wkt


def test_rejects_non_polygon():
    with pytest.raises(ValueError, match="polygon"):
        geojson_to_wkt({"type": "Point", "coordinates": [0, 0]})


def test_rejects_oversized_roi():
    huge = {"type": "Polygon", "coordinates": [[
        [0, 0], [40, 0], [40, 40], [0, 40], [0, 0]]]}
    with pytest.raises(ValueError, match="too large"):
        geojson_to_wkt(huge)


def test_rejects_self_intersecting():
    bowtie = {"type": "Polygon", "coordinates": [[
        [0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]}
    with pytest.raises(ValueError, match="Invalid"):
        geojson_to_wkt(bowtie)
