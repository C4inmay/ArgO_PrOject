from __future__ import annotations

from calendar import month_abbr
from typing import Any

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
SCIENCE_NOTES = {
    "TEMP": "Temperature patterns often reflect seasonal heating, monsoon-driven mixing, and upper-ocean stratification.",
    "PSAL": "Salinity patterns are often shaped by evaporation, rainfall, freshwater input, and horizontal mixing.",
    "PRES": "Depth-related pressure changes often highlight vertical structure and the transition into the thermocline.",
}


def generate_text(
    result: dict[str, Any],
    parsed: dict[str, Any],
    raw_query: str | None = None,
) -> str:
    if result["record_count"] == 0 or result["summary_value"] is None:
        return "No data available for the requested filters."

    variable_code = result["column"]
    variable_label = VARIABLE_LABELS.get(variable_code, variable_code.lower())
    unit = UNIT_MAP.get(variable_code, "")
    intent = result["intent"]
    summary_value = result["summary_value"]
    region_text = ", ".join(parsed.get("regions") or []) or "all available regions"
    year_text = str(parsed.get("year")) if parsed.get("year") else "all available years"
    months = parsed.get("months") or []
    month_text = _month_text(months)
    note = SCIENCE_NOTES.get(variable_code, "")

    if intent == "min":
        lead = f"Minimum {variable_label} is {summary_value:.2f} {unit}."
    elif intent == "max":
        lead = f"Maximum {variable_label} is {summary_value:.2f} {unit}."
    elif intent == "trend":
        lead = f"Average monthly {variable_label} is {summary_value:.2f} {unit}, and the chart shows how it changes through the year."
    elif intent == "compare":
        lead = f"The comparison shows mean {variable_label} conditions around {summary_value:.2f} {unit} across the selected groups."
    elif intent == "distribution":
        lead = f"The distribution chart summarizes how {variable_label} values are spread, with an overall mean of {summary_value:.2f} {unit}."
    elif intent == "map":
        lead = f"The map highlights the spatial distribution of {variable_label}, with an average value of {summary_value:.2f} {unit}."
    elif intent == "scatter":
        lead = f"The scatter plot shows how {variable_label} varies with latitude, with a mean of {summary_value:.2f} {unit}."
    elif intent == "depth":
        lead = f"The depth profile shows how {variable_label} changes with pressure, with a mean of {summary_value:.2f} {unit}."
    elif intent == "explain":
        lead = f"The selected {variable_label} observations average {summary_value:.2f} {unit}."
    else:
        lead = f"Average {variable_label} is {summary_value:.2f} {unit}."

    context = (
        f" This result uses {result['record_count']} observations from {region_text} during {year_text}"
        f" across {month_text}."
    )
    fallback_note = result.get("fallback_note")
    prefix = f"{fallback_note} " if fallback_note else ""
    return f"{prefix}{lead}{context} {note}".strip()


def _month_text(months: list[int]) -> str:
    if not months:
        return "all months"
    if len(months) == 1:
        return month_abbr[months[0]]
    return ", ".join(month_abbr[month] for month in months)
