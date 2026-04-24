from __future__ import annotations

from calendar import month_abbr
from datetime import UTC, datetime
from typing import Any

import pandas as pd

from app.argo_loader import DEFAULT_DEPTH_RANGE, DEFAULT_LAT_RANGE, DEFAULT_LON_RANGE, fetch_data, get_data
from app.geo_utils import clamp_lat_range, clamp_lon_range, region_to_bbox

VARIABLE_COLUMN_MAP = {
    "TEMP": "TEMP",
    "PSAL": "PSAL",
    "PRES": "PRES",
    "temperature": "TEMP",
    "salinity": "PSAL",
    "pressure": "PRES",
}
MIN_SUPPORTED_YEAR = 2000


def process_query(parsed: dict[str, Any], raw_query: str | None = None) -> dict[str, Any]:
    validation_message = validate_query(parsed)
    variable_column = VARIABLE_COLUMN_MAP.get(parsed.get("variable"), "TEMP")
    if validation_message:
        return _empty_result(
            parsed,
            variable_column=variable_column,
            fetch_context={},
            message=validation_message,
        )

    data, fetch_context = get_data_for_query(parsed)

    if data.empty:
        return _empty_result(
            parsed,
            variable_column=variable_column,
            fetch_context=fetch_context,
            message="No data available for the requested filters.",
        )

    filtered, fallback_note = _filter_data(data, parsed)
    if filtered.empty:
        return _empty_result(
            parsed,
            variable_column=variable_column,
            fetch_context=fetch_context,
            fallback_note=fallback_note,
            message="No data available for the requested filters.",
        )

    aggregated = aggregate_data(filtered, parsed, raw_query=raw_query)
    chart_type = decide_chart(parsed, raw_query=raw_query)
    summary_value = _compute_summary_value(filtered, aggregated, parsed, variable_column)

    return {
        "data": filtered,
        "aggregated": aggregated,
        "summary_value": summary_value,
        "variable": variable_column,
        "column": variable_column,
        "intent": parsed.get("intent") or "average",
        "chart_type": chart_type,
        "record_count": int(len(filtered)),
        "fetch_context": fetch_context,
        "fallback_note": fallback_note,
        "message": None,
    }


def validate_query(parsed: dict[str, Any]) -> str | None:
    errors = parsed.get("validation_errors") or []
    if errors:
        return errors[0]

    year = parsed.get("year")
    current_year = datetime.now(UTC).year
    if year is not None and (year < MIN_SUPPORTED_YEAR or year > current_year + 1):
        return "No data available for the requested year."

    return None


def get_data_for_query(parsed: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    lat_range = clamp_lat_range(parsed.get("lat_range")) or []
    lon_range = clamp_lon_range(parsed.get("lon_range")) or []
    regions = parsed.get("regions") or []

    if (not lat_range or not lon_range) and regions:
        bbox = _regions_to_bbox(regions)
        if bbox:
            lat_range = lat_range or bbox["lat_range"]
            lon_range = lon_range or bbox["lon_range"]

    lat_range = lat_range or list(DEFAULT_LAT_RANGE)
    lon_range = lon_range or list(DEFAULT_LON_RANGE)

    depth = parsed.get("depth")
    if depth is not None:
        depth_range = [max(depth - 5, 0.0), depth + 5]
    else:
        depth_range = list(DEFAULT_DEPTH_RANGE)

    data = fetch_data(lat_range, lon_range, depth_range)
    context = {
        "lat_range": lat_range,
        "lon_range": lon_range,
        "depth_range": depth_range,
        "used_regions": regions,
    }
    return data, context


def get_report_data() -> pd.DataFrame:
    frame = get_data()
    if frame.empty:
        return pd.DataFrame()
    return frame.sort_values("TIME").reset_index(drop=True)


def filter_dataset(
    data: pd.DataFrame,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    lat_range: list[float] | None = None,
    lon_range: list[float] | None = None,
    depth_range: list[float] | None = None,
) -> pd.DataFrame:
    if data.empty:
        return pd.DataFrame()

    filtered = data.copy()

    if start_date:
        start = pd.to_datetime(start_date, errors="coerce")
        if pd.notna(start):
            filtered = filtered[filtered["TIME"] >= start]
    if end_date:
        end = pd.to_datetime(end_date, errors="coerce")
        if pd.notna(end):
            filtered = filtered[filtered["TIME"] <= end]

    normalized_lat = clamp_lat_range(lat_range)
    if normalized_lat:
        filtered = filtered[filtered["LATITUDE"].between(normalized_lat[0], normalized_lat[1])]

    normalized_lon = clamp_lon_range(lon_range)
    if normalized_lon:
        filtered = filtered[filtered["LONGITUDE"].between(normalized_lon[0], normalized_lon[1])]

    normalized_depth = _normalize_depth_range(depth_range)
    if normalized_depth:
        filtered = filtered[filtered["PRES"].between(normalized_depth[0], normalized_depth[1])]

    return filtered.sort_values("TIME").reset_index(drop=True)


def aggregate_data(
    df: pd.DataFrame,
    query: dict[str, Any],
    *,
    raw_query: str | None = None,
) -> pd.DataFrame:
    variable_column = VARIABLE_COLUMN_MAP.get(query.get("variable"), "TEMP")
    intent = query.get("intent") or "average"
    text = (raw_query or "").lower()

    if df.empty:
        return pd.DataFrame()

    if intent == "trend":
        aggregated = (
            df.groupby("month", as_index=False)[variable_column]
            .mean()
            .sort_values("month")
        )
        aggregated["month_label"] = aggregated["month"].map(lambda value: month_abbr[int(value)])
        return aggregated

    if intent == "compare":
        if len(query.get("months") or []) >= 2 or any(token in text for token in [" vs ", " versus ", "compare"]):
            if len(query.get("regions") or []) >= 2 and "region" in text:
                return (
                    df.groupby("region", as_index=False)[variable_column]
                    .mean()
                    .sort_values("region")
                )
            if len(query.get("months") or []) >= 1:
                aggregated = (
                    df.groupby("month", as_index=False)[variable_column]
                    .mean()
                    .sort_values("month")
                )
                aggregated["month_label"] = aggregated["month"].map(lambda value: month_abbr[int(value)])
                return aggregated
        return (
            df.groupby("region", as_index=False)[variable_column]
            .mean()
            .sort_values("region")
        )

    if intent == "depth":
        return (
            df.groupby("PRES", as_index=False)[variable_column]
            .mean()
            .sort_values("PRES")
        )

    if intent in {"distribution", "map", "scatter"}:
        return df.copy()

    if intent == "min":
        value = float(df[variable_column].min())
    elif intent == "max":
        value = float(df[variable_column].max())
    else:
        value = float(df[variable_column].mean())

    return pd.DataFrame(
        {
            "label": ["Result"],
            variable_column: [value],
        }
    )


def decide_chart(query: dict[str, Any], *, raw_query: str | None = None) -> str:
    intent = query.get("intent") or "average"
    text = (raw_query or "").lower()

    if intent == "trend":
        return "line"
    if intent == "compare":
        return "bar"
    if intent == "distribution":
        return "histogram"
    if intent == "map":
        return "geo_scatter"
    if intent == "scatter" or "vs latitude" in text or "versus latitude" in text:
        return "scatter"
    if intent == "depth" or "vs depth" in text or "versus depth" in text:
        return "depth_profile"
    return "bar"


def _filter_data(data: pd.DataFrame, parsed: dict[str, Any]) -> tuple[pd.DataFrame, str | None]:
    filtered = data.copy()

    year = parsed.get("year")
    if year is not None:
        filtered = filtered[filtered["year"] == year]

    months = parsed.get("months") or ([parsed.get("month")] if parsed.get("month") is not None else [])
    if months:
        filtered = filtered[filtered["month"].isin(months)]

    depth = parsed.get("depth")
    if depth is not None:
        filtered = filtered[filtered["PRES"].between(depth - 5, depth + 5)]

    lat_range = parsed.get("lat_range") or []
    if len(lat_range) == 2:
        low, high = sorted(lat_range)
        filtered = filtered[filtered["LATITUDE"].between(low, high)]

    lon_range = parsed.get("lon_range") or []
    if len(lon_range) == 2:
        low, high = sorted(lon_range)
        filtered = filtered[filtered["LONGITUDE"].between(low, high)]

    filtered = filtered.sort_values("TIME").dropna()
    if not filtered.empty:
        return filtered, None

    fallback = _fallback_filter(data, parsed)
    return fallback


def _fallback_filter(data: pd.DataFrame, parsed: dict[str, Any]) -> tuple[pd.DataFrame, str | None]:
    base = data.copy()
    lat_range = parsed.get("lat_range") or []
    if len(lat_range) == 2:
        low, high = sorted(lat_range)
        base = base[base["LATITUDE"].between(low, high)]

    lon_range = parsed.get("lon_range") or []
    if len(lon_range) == 2:
        low, high = sorted(lon_range)
        base = base[base["LONGITUDE"].between(low, high)]

    depth = parsed.get("depth")
    if depth is not None:
        base = base[base["PRES"].between(depth - 5, depth + 5)]

    if base.empty:
        return pd.DataFrame(), None

    months = parsed.get("months") or ([parsed.get("month")] if parsed.get("month") is not None else [])
    year = parsed.get("year")

    if year is not None:
        nearest_year = _nearest_available(base["year"], year)
        if nearest_year is None:
            return pd.DataFrame(), None
        base = base[base["year"] == nearest_year]

    if months:
        nearest_month = _nearest_available(base["month"], months[0])
        if nearest_month is None:
            return pd.DataFrame(), None
        base = base[base["month"] == nearest_month]

    if base.empty:
        return pd.DataFrame(), None
    return base.sort_values("TIME").dropna(), "Showing closest available data."


def _nearest_available(series: pd.Series, target: int | float) -> int | None:
    available = sorted({int(value) for value in series.dropna().tolist()})
    if not available:
        return None
    return min(available, key=lambda value: abs(value - int(target)))


def _compute_summary_value(
    filtered: pd.DataFrame,
    aggregated: pd.DataFrame,
    parsed: dict[str, Any],
    variable_column: str,
) -> float | None:
    if filtered.empty:
        return None

    intent = parsed.get("intent") or "average"
    if intent == "min":
        return float(filtered[variable_column].min())
    if intent == "max":
        return float(filtered[variable_column].max())
    if intent in {"trend", "compare", "distribution", "map", "scatter", "depth", "explain"}:
        return float(filtered[variable_column].mean())
    if not aggregated.empty and variable_column in aggregated.columns:
        return float(aggregated[variable_column].iloc[0])
    return float(filtered[variable_column].mean())


def _empty_result(
    parsed: dict[str, Any],
    *,
    variable_column: str,
    fetch_context: dict[str, Any],
    fallback_note: str | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    return {
        "data": pd.DataFrame(),
        "aggregated": pd.DataFrame(),
        "summary_value": None,
        "variable": variable_column,
        "column": variable_column,
        "intent": parsed.get("intent") or "average",
        "chart_type": "bar",
        "record_count": 0,
        "fetch_context": fetch_context,
        "fallback_note": fallback_note,
        "message": message or "No data available for the requested filters.",
    }


def _regions_to_bbox(regions: list[str]) -> dict[str, list[float]] | None:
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


def _normalize_depth_range(depth_range: list[float] | None) -> list[float]:
    if not depth_range or len(depth_range) != 2:
        return []
    low, high = float(depth_range[0]), float(depth_range[1])
    return [min(low, high), max(low, high)]
