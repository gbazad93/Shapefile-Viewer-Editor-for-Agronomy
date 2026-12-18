"""Tiny in-memory layers. No sample files and no network."""

import geopandas as gpd
from shapely.geometry import LineString, box

PROJECTED = "EPSG:32615"


def squares():
    """Three non-overlapping 10 m squares. Two of them share zone A."""
    return gpd.GeoDataFrame(
        {"zone": ["A", "A", "B"], "yield_bu": [10.0, 20.0, 30.0]},
        geometry=[
            box(0, 0, 10, 10),
            box(10, 0, 20, 10),
            box(0, 10, 10, 20),
        ],
        crs=PROJECTED,
    )


def one_square():
    """A single 10 m by 10 m square. Area is 100."""
    return gpd.GeoDataFrame(
        {"zone": ["A"]},
        geometry=[box(0, 0, 10, 10)],
        crs=PROJECTED,
    )


def ditch():
    """A line 30 m east, then 40 m north. Length is 70."""
    return gpd.GeoDataFrame(
        {"name": ["ditch"]},
        geometry=[LineString([(0, 0), (30, 0), (30, 40)])],
        crs=PROJECTED,
    )
