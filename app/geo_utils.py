from __future__ import annotations

from typing import Any

REGION_BOUNDING_BOXES: dict[str, dict[str, list[float]]] = {
    "Arabian Sea": {"lat_range": [5.0, 25.0], "lon_range": [60.0, 75.0]},
    "Bay of Bengal": {"lat_range": [5.0, 25.0], "lon_range": [80.0, 95.0]},
    "Indian Ocean": {"lat_range": [-30.0, 30.0], "lon_range": [40.0, 110.0]},
}


def region_to_bbox(region_name: str) -> dict[str, list[float]] | None:
    normalized = region_name.strip().lower()
    for label, bbox in REGION_BOUNDING_BOXES.items():
        if normalized == label.lower():
            return {
                "lat_range": list(bbox["lat_range"]),
                "lon_range": list(bbox["lon_range"]),
            }
    return None


def assign_region(lat: float, lon: float) -> str:
    if lat is None or lon is None:
        return "Open Ocean"

    if 5 <= lat <= 25 and 60 <= lon <= 75:
        return "Arabian Sea"
    if 5 <= lat <= 25 and 80 <= lon <= 95:
        return "Bay of Bengal"
    if -30 <= lat <= 30 and 40 <= lon <= 110:
        return "Indian Ocean"
    return "Open Ocean"


def normalize_range(values: list[float] | tuple[float, float] | None) -> list[float]:
    if not values or len(values) != 2:
        return []
    low, high = float(values[0]), float(values[1])
    return [min(low, high), max(low, high)]


def clamp_lat_range(lat_range: list[float] | None) -> list[float]:
    normalized = normalize_range(lat_range)
    if not normalized:
        return []
    low, high = normalized
    if high < -90 or low > 90:
        return []
    return [max(low, -90.0), min(high, 90.0)]


def clamp_lon_range(lon_range: list[float] | None) -> list[float]:
    normalized = normalize_range(lon_range)
    if not normalized:
        return []
    low, high = normalized
    if high < -180 or low > 180:
        return []
    return [max(low, -180.0), min(high, 180.0)]
