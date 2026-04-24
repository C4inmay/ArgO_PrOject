from __future__ import annotations

import re
from typing import Any

from app.geo_utils import normalize_range, region_to_bbox
from app.models import ParsedQuery

MONTH_ALIASES = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
REGION_ALIASES = {
    "arabian sea": "Arabian Sea",
    "bay of bengal": "Bay of Bengal",
    "indian ocean": "Indian Ocean",
}
MAX_QUERY_DEPTH = 12000.0


def parse_query(query: str) -> dict[str, Any]:
    text = query.strip()
    normalized = text.lower()
    regions = _extract_regions(normalized)
    months = _extract_months(normalized)
    explicit_lat_range = _extract_coordinate_range(normalized, "lat")
    explicit_lon_range = _extract_coordinate_range(normalized, "lon")

    lat_range = explicit_lat_range
    lon_range = explicit_lon_range
    if not lat_range or not lon_range:
        bbox = _regions_to_bbox(regions)
        if bbox:
            lat_range = lat_range or bbox["lat_range"]
            lon_range = lon_range or bbox["lon_range"]

    validation_errors: list[str] = []
    if explicit_lat_range and not _is_valid_axis_range(explicit_lat_range, lower=-90.0, upper=90.0):
        validation_errors.append("Invalid latitude range.")
    if explicit_lon_range and not _is_valid_axis_range(explicit_lon_range, lower=-180.0, upper=180.0):
        validation_errors.append("Invalid longitude range.")

    depth = _extract_depth(normalized)
    if depth is not None and (depth < 0 or depth > MAX_QUERY_DEPTH):
        validation_errors.append("Invalid depth.")

    parsed = ParsedQuery(
        variable=_extract_variable(normalized),
        intent=_extract_intent(normalized),
        regions=regions,
        month=months[0] if months else None,
        months=months,
        year=_extract_year(normalized),
        depth=depth,
        lat_range=normalize_range(lat_range),
        lon_range=normalize_range(lon_range),
        validation_errors=validation_errors,
    )
    return parsed.model_dump()


def _extract_variable(text: str) -> str:
    if any(token in text for token in ["salinity", "psal"]):
        return "PSAL"
    if any(token in text for token in ["pressure", "pres"]):
        return "PRES"
    if any(token in text for token in ["temperature", "temp", "sst"]):
        return "TEMP"
    return "TEMP"


def _extract_intent(text: str) -> str:
    if any(token in text for token in ["distribution", "histogram", "spread"]):
        return "distribution"
    if "map" in text or "spatial" in text:
        return "map"
    if any(token in text for token in ["vs latitude", "versus latitude", "against latitude"]):
        return "scatter"
    if any(token in text for token in ["vs depth", "versus depth", "depth profile", "profile with depth"]):
        return "depth"
    if any(token in text for token in ["compare", " versus ", " vs "]) and not any(
        token in text for token in ["vs latitude", "versus latitude", "vs depth", "versus depth"]
    ):
        return "compare"
    if any(token in text for token in ["monthly trend", "trend", "time series", "timeseries", "over time"]):
        return "trend"
    if any(token in text for token in ["pattern", "summary", "summarize", "explain"]):
        return "explain"
    if any(token in text for token in ["maximum", "max", "highest"]):
        return "max"
    if any(token in text for token in ["minimum", "min", "lowest"]):
        return "min"
    if any(token in text for token in ["average", "avg", "mean"]):
        return "average"
    return "average"


def _extract_regions(text: str) -> list[str]:
    regions = [label for alias, label in REGION_ALIASES.items() if alias in text]
    return list(dict.fromkeys(regions))


def _regions_to_bbox(regions: list[str]) -> dict[str, list[float]] | None:
    if not regions:
        return None

    lat_values: list[float] = []
    lon_values: list[float] = []
    for region in regions:
        bbox = region_to_bbox(region)
        if not bbox:
            continue
        lat_values.extend(bbox["lat_range"])
        lon_values.extend(bbox["lon_range"])

    if not lat_values or not lon_values:
        return None

    return {
        "lat_range": [min(lat_values), max(lat_values)],
        "lon_range": [min(lon_values), max(lon_values)],
    }


def _extract_months(text: str) -> list[int]:
    matches: list[tuple[int, int]] = []
    for alias, month_number in MONTH_ALIASES.items():
        for match in re.finditer(rf"\b{re.escape(alias)}\b", text):
            matches.append((match.start(), month_number))

    matches.sort(key=lambda item: item[0])
    return list(dict.fromkeys(month for _, month in matches))


def _extract_year(text: str) -> int | None:
    match = re.search(r"\b(19\d{2}|20\d{2}|21\d{2})\b", text)
    return int(match.group(1)) if match else None


def _extract_depth(text: str) -> float | None:
    patterns = [
        r"depth\s+(\d+(?:\.\d+)?)\s*(?:m|meter|meters)?",
        r"at\s+(\d+(?:\.\d+)?)\s*(?:m|meter|meters)\b",
        r"(\d+(?:\.\d+)?)\s*(?:m|meter|meters)\s+depth",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return float(match.group(1))
    return None


def _extract_coordinate_range(text: str, axis: str) -> list[float]:
    axis_tokens = {
        "lat": ("lat", "latitude"),
        "lon": ("lon", "longitude"),
    }[axis]
    axis_group = "|".join(re.escape(token) for token in axis_tokens)
    patterns = [
        rf"(?:{axis_group})\s*(?:between|from)\s*(-?\d+(?:\.\d+)?)\s*(?:and|to)\s*(-?\d+(?:\.\d+)?)",
        rf"(?:between|from)\s*(-?\d+(?:\.\d+)?)\s*(?:and|to)\s*(-?\d+(?:\.\d+)?)\s*(?:degrees\s+)?(?:{axis_group})",
        rf"(-?\d+(?:\.\d+)?)\s*(?:and|to)\s*(-?\d+(?:\.\d+)?)\s*(?:degrees\s+)?(?:{axis_group})",
        rf"(?:{axis_group})\s*range\s*(-?\d+(?:\.\d+)?)\s*(?:and|to)\s*(-?\d+(?:\.\d+)?)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            start, end = float(match.group(1)), float(match.group(2))
            return [start, end]
    return []


def _is_valid_axis_range(values: list[float], *, lower: float, upper: float) -> bool:
    if len(values) != 2:
        return False
    return all(lower <= value <= upper for value in values)
