from __future__ import annotations

from pathlib import Path
from threading import Lock

import pandas as pd

from app.geo_utils import clamp_lat_range, clamp_lon_range, normalize_range

REQUIRED_COLUMNS = ["TIME", "LATITUDE", "LONGITUDE", "TEMP", "PSAL", "PRES"]
OUTPUT_COLUMNS = REQUIRED_COLUMNS + ["month", "year", "region", "FLOAT_ID"]
CACHE_PATH = Path(__file__).resolve().parents[1] / "data" / "cache.csv"
LEGACY_CSV_GLOB = "argo_*.csv"
DEFAULT_LAT_RANGE = [-30.0, 30.0]
DEFAULT_LON_RANGE = [40.0, 110.0]
DEFAULT_DEPTH_RANGE = [0.0, 500.0]
DEFAULT_FLOAT_LIMIT = 500

data_cache: dict[str, pd.DataFrame] = {}
legacy_cache: pd.DataFrame | None = None
_cache_lock = Lock()


def empty_dataframe() -> pd.DataFrame:
    return pd.DataFrame(columns=OUTPUT_COLUMNS)


def get_data(force_refresh: bool = False) -> pd.DataFrame:
    return fetch_data(
        DEFAULT_LAT_RANGE,
        DEFAULT_LON_RANGE,
        DEFAULT_DEPTH_RANGE,
        force_refresh=force_refresh,
    )


def fetch_data(
    lat_range: list[float] | None,
    lon_range: list[float] | None,
    depth_range: list[float] | None,
    *,
    force_refresh: bool = False,
) -> pd.DataFrame:
    normalized_lat = clamp_lat_range(lat_range) or list(DEFAULT_LAT_RANGE)
    normalized_lon = clamp_lon_range(lon_range) or list(DEFAULT_LON_RANGE)
    normalized_depth = normalize_range(depth_range) or list(DEFAULT_DEPTH_RANGE)
    cache_key = _build_cache_key(normalized_lat, normalized_lon, normalized_depth)

    with _cache_lock:
        if not force_refresh and cache_key in data_cache:
            return data_cache[cache_key].copy()

        fetched = _apply_bbox_filters(_load_disk_cache(), normalized_lat, normalized_lon, normalized_depth)
        if fetched.empty:
            fetched = _apply_bbox_filters(_load_legacy_csv_data(), normalized_lat, normalized_lon, normalized_depth)
        if fetched.empty or force_refresh:
            refreshed = _fetch_and_prepare_data(normalized_lat, normalized_lon, normalized_depth)
            if not refreshed.empty:
                fetched = refreshed

        data_cache[cache_key] = fetched
        if not fetched.empty and cache_key == _build_cache_key(DEFAULT_LAT_RANGE, DEFAULT_LON_RANGE, DEFAULT_DEPTH_RANGE):
            _save_disk_cache(fetched)

        return fetched.copy()


def _load_disk_cache() -> pd.DataFrame:
    if not CACHE_PATH.exists():
        return empty_dataframe()

    try:
        frame = pd.read_csv(
            CACHE_PATH,
            parse_dates=["TIME"],
            low_memory=False,
            usecols=lambda column: column.upper() in {"TIME", "LATITUDE", "LONGITUDE", "TEMP", "PSAL", "PRES", "MONTH", "YEAR", "REGION"},
        )
    except Exception:
        return empty_dataframe()

    return _standardize_dataframe(frame)


def _save_disk_cache(frame: pd.DataFrame) -> None:
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(CACHE_PATH, index=False)
    except Exception:
        pass


def _fetch_and_prepare_data(
    lat_range: list[float],
    lon_range: list[float],
    depth_range: list[float],
) -> pd.DataFrame:
    try:
        from argopy import DataFetcher
    except Exception:
        return empty_dataframe()

    try:
        dataset = DataFetcher().region(
            [lon_range[0], lon_range[1], lat_range[0], lat_range[1], depth_range[0], depth_range[1]]
        ).to_xarray()
        frame = dataset.to_dataframe().reset_index()
    except Exception:
        return empty_dataframe()

    return _standardize_dataframe(frame)


def _load_legacy_csv_data() -> pd.DataFrame:
    global legacy_cache

    if legacy_cache is not None:
        return legacy_cache.copy()

    frames: list[pd.DataFrame] = []
    for csv_path in sorted(CACHE_PATH.parent.glob(LEGACY_CSV_GLOB)):
        if csv_path.name == CACHE_PATH.name:
            continue
        try:
            frames.append(
                pd.read_csv(
                    csv_path,
                    low_memory=False,
                    usecols=lambda column: column.upper() in {
                        "TIME",
                        "LATITUDE",
                        "LONGITUDE",
                        "TEMP",
                        "PSAL",
                        "PRES",
                        "PLATFORM_NUMBER",
                        "REGION",
                        "YEAR",
                    },
                )
            )
        except Exception:
            continue

    if not frames:
        return empty_dataframe()

    legacy_cache = _standardize_dataframe(pd.concat(frames, ignore_index=True))
    return legacy_cache.copy()


def _standardize_dataframe(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return empty_dataframe()

    normalized_columns = {column.upper(): column for column in frame.columns}
    selected: dict[str, pd.Series] = {}
    for required in REQUIRED_COLUMNS:
        source = normalized_columns.get(required)
        if source is None:
            return empty_dataframe()
        selected[required] = frame[source]

    data = pd.DataFrame(selected)

    data["TIME"] = pd.to_datetime(data["TIME"], errors="coerce")
    numeric_columns = ["LATITUDE", "LONGITUDE", "TEMP", "PSAL", "PRES"]
    for column in numeric_columns:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    data = data.dropna(subset=["TIME", "LATITUDE", "LONGITUDE", "PRES"])
    if data.empty:
        return empty_dataframe()

    if "MONTH" in normalized_columns:
        data["month"] = pd.to_numeric(frame[normalized_columns["MONTH"]], errors="coerce")
    else:
        data["month"] = data["TIME"].dt.month

    if "YEAR" in normalized_columns:
        data["year"] = pd.to_numeric(frame[normalized_columns["YEAR"]], errors="coerce")
    else:
        data["year"] = data["TIME"].dt.year

    if "REGION" in normalized_columns:
        data["region"] = frame[normalized_columns["REGION"]].fillna("Open Ocean").astype(str)
    else:
        data["region"] = _assign_regions_vectorized(data)
    data["FLOAT_ID"] = _extract_float_ids(frame).reindex(data.index).fillna("unknown-float").to_numpy()

    data = data.dropna(subset=["year"]).sort_values("TIME").reset_index(drop=True)
    data["year"] = data["year"].astype(int)
    data["month"] = data["month"].astype(int)
    data["FLOAT_ID"] = data["FLOAT_ID"].astype(str)

    return data[OUTPUT_COLUMNS]


def _apply_bbox_filters(
    frame: pd.DataFrame,
    lat_range: list[float],
    lon_range: list[float],
    depth_range: list[float],
) -> pd.DataFrame:
    if frame.empty:
        return empty_dataframe()

    filtered = frame[
        frame["LATITUDE"].between(lat_range[0], lat_range[1])
        & frame["LONGITUDE"].between(lon_range[0], lon_range[1])
        & frame["PRES"].between(depth_range[0], depth_range[1])
    ]
    if filtered.empty:
        return empty_dataframe()
    return filtered.reset_index(drop=True)


def _build_cache_key(lat_range: list[float], lon_range: list[float], depth_range: list[float]) -> str:
    return (
        f"lat{lat_range[0]:g}_{lat_range[1]:g}"
        f"_lon{lon_range[0]:g}_{lon_range[1]:g}"
        f"_depth{depth_range[0]:g}_{depth_range[1]:g}"
    )


def get_float_positions(limit: int = DEFAULT_FLOAT_LIMIT) -> list[dict[str, float | str]]:
    source = _load_legacy_csv_data()
    if source.empty:
        source = get_data()
    if source.empty:
        return []

    usable = source.dropna(subset=["LATITUDE", "LONGITUDE", "TIME", "FLOAT_ID"])
    if usable.empty:
        return []

    latest = (
        usable.sort_values("TIME")
        .groupby("FLOAT_ID", as_index=False)
        .tail(1)
        .sort_values("TIME", ascending=False)
        .head(limit)
    )
    return [
        {
            "id": row.FLOAT_ID,
            "lat": float(row.LATITUDE),
            "lon": float(row.LONGITUDE),
        }
        for row in latest.itertuples()
    ]


def _extract_float_ids(frame: pd.DataFrame) -> pd.Series:
    normalized_columns = {column.upper(): column for column in frame.columns}
    for candidate in ["PLATFORM_NUMBER", "FLOAT_ID", "WMO", "PLATFORM"]:
        source = normalized_columns.get(candidate)
        if source is not None:
            return frame[source].fillna("unknown-float").astype(str).reset_index(drop=True)
    return pd.Series([f"observation-{index}" for index in range(len(frame))])


def _assign_regions_vectorized(frame: pd.DataFrame) -> pd.Series:
    latitudes = frame["LATITUDE"]
    longitudes = frame["LONGITUDE"]
    regions = pd.Series("Open Ocean", index=frame.index, dtype="object")

    arabian_mask = latitudes.between(5, 25) & longitudes.between(60, 75)
    bengal_mask = latitudes.between(5, 25) & longitudes.between(80, 95)
    indian_mask = latitudes.between(-30, 30) & longitudes.between(40, 110)

    regions.loc[indian_mask] = "Indian Ocean"
    regions.loc[arabian_mask] = "Arabian Sea"
    regions.loc[bengal_mask] = "Bay of Bengal"
    return regions
