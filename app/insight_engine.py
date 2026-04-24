from __future__ import annotations

from calendar import month_abbr
from typing import Any

import pandas as pd

VARIABLE_LABELS = {
    "TEMP": "temperature",
    "PSAL": "salinity",
    "PRES": "pressure",
}
UNIT_MAP = {
    "TEMP": "deg C",
    "PSAL": "PSU",
    "PRES": "dbar",
}
COMPARE_THRESHOLDS = {
    "TEMP": 0.5,
    "PSAL": 0.2,
    "PRES": 5.0,
}
MIN_INSIGHT_ROWS = 20


def compute_insights(
    df: pd.DataFrame,
    variable: str,
    *,
    parsed: dict[str, Any] | None = None,
    aggregated: pd.DataFrame | None = None,
) -> dict[str, Any]:
    if df.empty or variable not in df.columns:
        return _empty_insights("No sufficient data to generate insights")

    usable = _prepare_frame(df, variable)
    if usable.empty:
        return _empty_insights("No sufficient data to generate insights")

    limited = len(usable) < MIN_INSIGHT_ROWS
    parsed = parsed or {}
    mean_val = _safe_float(usable[variable].mean())
    std_val = _safe_float(usable[variable].std())
    trend_summary = _compute_monthly_trend(usable, variable)
    depth_summary = _compute_depth_behavior(usable, variable)
    correlation = _compute_correlations(usable, variable)
    comparison = _compute_comparison_details(
        usable,
        variable,
        parsed=parsed,
        aggregated=aggregated,
    )

    return {
        "mean": mean_val,
        "std": std_val,
        "trend": trend_summary["direction"],
        "trend_strength": trend_summary["strength"],
        "trend_change": trend_summary["change"],
        "depth_behavior": depth_summary["behavior"],
        "depth_change": depth_summary["change"],
        "correlation": correlation,
        "comparison": comparison,
        "limited": limited,
        "status": "limited" if limited else "ok",
        "parsed": parsed,
    }


def generate_insight_text(
    insights: dict[str, Any],
    variable: str,
    *,
    parsed: dict[str, Any] | None = None,
) -> str:
    status = insights.get("status")
    if status == "insufficient":
        return "No sufficient data to generate insights"

    parsed = parsed or insights.get("parsed") or {}
    label = VARIABLE_LABELS.get(variable, variable.lower())
    unit = UNIT_MAP.get(variable, "")
    mean_val = insights.get("mean")
    std_val = insights.get("std")
    trend = insights.get("trend", "stable")
    trend_strength = insights.get("trend_strength", "slight")
    depth_behavior = insights.get("depth_behavior", "no clear depth trend")
    correlation = insights.get("correlation", {})
    intent = parsed.get("intent") or "average"

    if mean_val is None:
        return "No sufficient data to generate insights"

    primary = _intent_primary_text(
        intent,
        variable,
        parsed,
        insights,
    )
    secondary_parts = _general_secondary_parts(
        label,
        unit,
        mean_val,
        std_val,
        trend,
        trend_strength,
        depth_behavior,
        correlation,
    )

    pieces = [primary] if primary else []
    pieces.extend(part for part in secondary_parts if part)

    return " ".join(piece.strip() for piece in pieces if piece).strip()


def _prepare_frame(df: pd.DataFrame, variable: str) -> pd.DataFrame:
    columns = [column for column in [variable, "month", "LATITUDE", "LONGITUDE", "PRES", "region"] if column in df.columns]
    usable = df[columns].copy()
    usable[variable] = pd.to_numeric(usable[variable], errors="coerce")

    for column in ["month", "LATITUDE", "LONGITUDE", "PRES"]:
        if column in usable.columns:
            usable[column] = pd.to_numeric(usable[column], errors="coerce")

    usable = usable.dropna(subset=[variable])
    if usable.empty:
        return usable
    return usable.reset_index(drop=True)


def _compute_monthly_trend(df: pd.DataFrame, variable: str) -> dict[str, Any]:
    if "month" not in df.columns:
        return {"direction": "stable", "strength": "slight", "change": 0.0}

    monthly_avg = (
        df.dropna(subset=["month"])
        .groupby("month", as_index=False)[variable]
        .mean()
        .sort_values("month")
    )
    if len(monthly_avg) < 2:
        return {"direction": "stable", "strength": "slight", "change": 0.0}

    first_value = monthly_avg[variable].iloc[0]
    last_value = monthly_avg[variable].iloc[-1]
    if pd.isna(first_value) or pd.isna(last_value):
        return {"direction": "stable", "strength": "slight", "change": 0.0}

    change = float(last_value - first_value)
    magnitude = abs(change)
    if magnitude < 0.2:
        return {"direction": "stable", "strength": "slight", "change": change}
    if change > 0:
        return {
            "direction": "increasing",
            "strength": "clear" if magnitude >= 0.8 else "slight",
            "change": change,
        }
    return {
        "direction": "decreasing",
        "strength": "clear" if magnitude >= 0.8 else "slight",
        "change": change,
    }


def _compute_depth_behavior(df: pd.DataFrame, variable: str) -> dict[str, Any]:
    if "PRES" not in df.columns:
        return {"behavior": "no clear depth trend", "change": 0.0}

    depth_profile = (
        df.dropna(subset=["PRES"])
        .groupby("PRES", as_index=False)[variable]
        .mean()
        .sort_values("PRES")
    )
    if len(depth_profile) < 2:
        return {"behavior": "no clear depth trend", "change": 0.0}

    first_value = depth_profile[variable].iloc[0]
    last_value = depth_profile[variable].iloc[-1]
    if pd.isna(first_value) or pd.isna(last_value):
        return {"behavior": "no clear depth trend", "change": 0.0}

    change = float(last_value - first_value)
    if last_value < first_value:
        return {"behavior": "decreases with depth", "change": change}
    return {"behavior": "no clear depth trend", "change": change}


def _compute_correlations(df: pd.DataFrame, variable: str) -> dict[str, float | None]:
    available = [column for column in [variable, "LATITUDE", "LONGITUDE", "PRES"] if column in df.columns]
    if len(available) < 2:
        return {"latitude": None, "longitude": None, "depth": None}

    corr_frame = df[available].dropna()
    if len(corr_frame) < 2:
        return {"latitude": None, "longitude": None, "depth": None}

    corr = corr_frame.corr(numeric_only=True)
    return {
        "latitude": _matrix_value(corr, variable, "LATITUDE"),
        "longitude": _matrix_value(corr, variable, "LONGITUDE"),
        "depth": _matrix_value(corr, variable, "PRES"),
    }


def _compute_comparison_details(
    df: pd.DataFrame,
    variable: str,
    *,
    parsed: dict[str, Any],
    aggregated: pd.DataFrame | None,
) -> dict[str, Any] | None:
    intent = parsed.get("intent")
    if intent != "compare":
        return None

    comparison_frame = _comparison_frame(df, variable, parsed, aggregated)
    if comparison_frame is None or len(comparison_frame) < 2:
        return None

    top_two = comparison_frame.head(2).reset_index(drop=True)
    left = top_two.iloc[0]
    right = top_two.iloc[1]
    diff = abs(float(right[variable]) - float(left[variable]))
    higher_label = str(left["group"]) if float(left[variable]) >= float(right[variable]) else str(right["group"])
    higher_value = max(float(left[variable]), float(right[variable]))
    lower_value = min(float(left[variable]), float(right[variable]))

    return {
        "groups": top_two.to_dict(orient="records"),
        "difference": diff,
        "higher_group": higher_label,
        "higher_value": higher_value,
        "lower_value": lower_value,
        "minimal_variation": diff < COMPARE_THRESHOLDS.get(variable, 0.5),
        "threshold": COMPARE_THRESHOLDS.get(variable, 0.5),
    }


def _comparison_frame(
    df: pd.DataFrame,
    variable: str,
    parsed: dict[str, Any],
    aggregated: pd.DataFrame | None,
) -> pd.DataFrame | None:
    if aggregated is not None and not aggregated.empty:
        if "month_label" in aggregated.columns and variable in aggregated.columns:
            ordered = aggregated.copy()
            if "month" in ordered.columns:
                ordered = ordered.sort_values("month")
            return ordered[["month_label", variable]].rename(columns={"month_label": "group"})
        if "region" in aggregated.columns and variable in aggregated.columns:
            return aggregated[["region", variable]].rename(columns={"region": "group"}).sort_values("group")

    months = parsed.get("months") or []
    if months and "month" in df.columns:
        grouped = (
            df[df["month"].isin(months)]
            .groupby("month", as_index=False)[variable]
            .mean()
            .sort_values("month")
        )
        if grouped.empty:
            return None
        grouped["group"] = grouped["month"].map(lambda value: month_abbr[int(value)])
        return grouped[["group", variable]]

    if "region" in df.columns:
        grouped = df.groupby("region", as_index=False)[variable].mean().sort_values(variable, ascending=False)
        if grouped.empty:
            return None
        return grouped.rename(columns={"region": "group"})[["group", variable]]

    return None


def _intent_primary_text(
    intent: str,
    variable: str,
    parsed: dict[str, Any],
    insights: dict[str, Any],
) -> str:
    label = VARIABLE_LABELS.get(variable, variable.lower())
    unit = UNIT_MAP.get(variable, "")

    if intent == "compare":
        return _comparison_text(label, unit, insights.get("comparison"), parsed)
    if intent == "trend":
        return _trend_primary_text(label, insights.get("trend"), insights.get("trend_strength"))
    if intent == "distribution":
        return _distribution_text(label, insights.get("std"), insights.get("mean"))
    if parsed.get("depth") is not None or intent == "depth":
        return _depth_primary_text(label, insights.get("depth_behavior"))
    if intent == "map":
        return f"The spatial pattern highlights how {label} varies across the selected ocean area."
    return f"The average {label} is {insights.get('mean'):.2f} {unit} across the selected data."


def _comparison_text(
    label: str,
    unit: str,
    comparison: dict[str, Any] | None,
    parsed: dict[str, Any],
) -> str:
    if not comparison:
        return f"The selected groups show comparable {label} conditions overall."

    groups = comparison["groups"]
    left = groups[0]
    right = groups[1]
    diff = comparison["difference"]
    display_diff = 0.01 if 0 < diff < 0.01 else diff
    higher_group = comparison["higher_group"]
    group_a = str(left["group"])
    group_b = str(right["group"])

    if comparison["minimal_variation"]:
        return (
            f"{label.capitalize()} levels in {group_a} and {group_b} show minimal variation, indicating stable "
            f"conditions. {higher_group} is slightly higher by {display_diff:.2f} {unit}, but the difference is negligible."
        )

    return (
        f"A noticeable difference is observed between {group_a} and {group_b}, suggesting variation in {label} "
        f"conditions. {higher_group} is higher by {display_diff:.2f} {unit}."
    )


def _trend_primary_text(label: str, trend: str, strength: str) -> str:
    if trend == "stable" or strength == "slight":
        if trend == "increasing":
            return f"Only a slight increasing trend is observed, indicating relatively stable conditions."
        if trend == "decreasing":
            return f"Only a slight decreasing trend is observed, indicating relatively stable conditions."
        return "Only a slight trend is observed, indicating relatively stable conditions."

    return f"A clear {trend} trend is observed in {label}, suggesting a meaningful temporal shift."


def _distribution_text(label: str, std_val: float | None, mean_val: float | None) -> str:
    variability = _variability_text(std_val, mean_val or 0.0)
    if variability == "low variability":
        return f"{label.capitalize()} values are tightly clustered, indicating consistent conditions."
    return f"High variability is observed in the {label} distribution, suggesting heterogeneous conditions."


def _depth_primary_text(label: str, depth_behavior: str) -> str:
    if depth_behavior == "decreases with depth":
        return f"{label.capitalize()} decreases with depth, suggesting thermocline-like vertical structure."
    return f"{label.capitalize()} shows no strong depth dependence in the selected data."


def _general_secondary_parts(
    label: str,
    unit: str,
    mean_val: float,
    std_val: float | None,
    trend: str,
    trend_strength: str,
    depth_behavior: str,
    correlation: dict[str, float | None],
) -> list[str]:
    parts = [
        f"The average {label} is {mean_val:.2f} {unit} with {_variability_text(std_val, mean_val)}.",
        _general_trend_text(label, trend, trend_strength),
        _general_depth_text(label, depth_behavior),
    ]

    latitude_text = _correlation_text("latitude", correlation.get("latitude"))
    if latitude_text:
        parts.append(f"{label.capitalize()} {latitude_text}.")

    depth_text = _correlation_text("depth", correlation.get("depth"))
    if depth_text:
        parts.append(f"The depth relationship {depth_text}.")

    return parts


def _general_trend_text(label: str, trend: str, strength: str) -> str:
    if trend == "increasing":
        qualifier = "a gradual" if strength == "slight" else "a clear"
        return f"{label.capitalize()} shows {qualifier} increasing monthly trend."
    if trend == "decreasing":
        qualifier = "a gradual" if strength == "slight" else "a clear"
        return f"{label.capitalize()} shows {qualifier} decreasing monthly trend."
    return f"{label.capitalize()} remains relatively stable across monthly averages."


def _general_depth_text(label: str, depth_behavior: str) -> str:
    if depth_behavior == "decreases with depth":
        return f"{label.capitalize()} decreases with depth, suggesting vertical structure in the water column."
    return f"{label.capitalize()} shows no clear depth trend."


def _matrix_value(corr: pd.DataFrame, variable: str, column: str) -> float | None:
    if variable not in corr.index or column not in corr.columns:
        return None
    return _safe_float(corr.loc[variable, column])


def _safe_float(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)


def _variability_text(std_val: float | None, mean_val: float) -> str:
    if std_val is None:
        return "limited variability information"
    if mean_val == 0:
        return "low variability" if abs(std_val) < 1 else "moderate variability"

    ratio = abs(std_val / mean_val)
    if ratio < 0.1:
        return "low variability"
    if ratio < 0.3:
        return "moderate variability"
    return "high variability"


def _correlation_text(axis_label: str, corr_value: float | None) -> str:
    if corr_value is None:
        return ""
    if abs(corr_value) < 0.2:
        return f"shows a weak relationship with {axis_label}"

    strength = _correlation_strength(abs(corr_value))
    direction = "positively correlated with" if corr_value > 0 else "negatively correlated with"
    return f"is {strength} {direction} {axis_label}"


def _correlation_strength(value: float) -> str:
    if value >= 0.7:
        return "strongly"
    if value >= 0.4:
        return "moderately"
    return "weakly"


def _empty_insights(message: str) -> dict[str, Any]:
    return {
        "mean": None,
        "std": None,
        "trend": "stable",
        "trend_strength": "slight",
        "trend_change": 0.0,
        "depth_behavior": "no clear depth trend",
        "depth_change": 0.0,
        "correlation": {
            "latitude": None,
            "longitude": None,
            "depth": None,
        },
        "comparison": None,
        "limited": True,
        "status": "insufficient",
        "message": message,
        "parsed": {},
    }
