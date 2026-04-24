from __future__ import annotations

import json
from typing import Any

import plotly.graph_objects as go

VARIABLE_LABELS = {
    "TEMP": "Temperature",
    "PSAL": "Salinity",
    "PRES": "Pressure",
}
MAX_SCATTER_POINTS = 500
MAX_HISTOGRAM_POINTS = 2500


def create_chart(
    result: dict[str, Any],
    parsed: dict[str, Any],
    raw_query: str | None = None,
) -> dict[str, Any]:
    if result["record_count"] == 0:
        return {}

    chart_type = result.get("chart_type", "bar")
    variable_column = result["column"]
    variable_label = VARIABLE_LABELS.get(variable_column, variable_column)
    aggregated = result["aggregated"]
    data = result["data"]

    try:
        if chart_type == "line":
            if aggregated.empty:
                return {}
            x_values = aggregated["month_label"] if "month_label" in aggregated.columns else aggregated.iloc[:, 0]
            fig = go.Figure(
                data=[
                    go.Scatter(
                        x=x_values.tolist(),
                        y=aggregated[variable_column].tolist(),
                        mode="lines+markers",
                        line={"color": "#0284c7", "width": 3},
                        marker={"size": 7},
                    )
                ]
            )
        elif chart_type == "bar":
            if aggregated.empty:
                return {}
            x_column = _bar_x_column(aggregated, variable_column)
            fig = go.Figure(
                data=[
                    go.Bar(
                        x=aggregated[x_column].astype(str).tolist(),
                        y=aggregated[variable_column].tolist(),
                        marker_color="#0284c7",
                    )
                ]
            )
        elif chart_type == "histogram":
            histogram_data = _sample_frame(data, MAX_HISTOGRAM_POINTS)
            fig = go.Figure(
                data=[
                    go.Histogram(
                        x=histogram_data[variable_column].tolist(),
                        nbinsx=24,
                        marker_color="#0284c7",
                    )
                ]
            )
        elif chart_type == "geo_scatter":
            map_data = _sample_frame(data, MAX_SCATTER_POINTS)
            fig = go.Figure(
                data=[
                    go.Scattergeo(
                        lat=map_data["LATITUDE"].tolist(),
                        lon=map_data["LONGITUDE"].tolist(),
                        text=map_data["region"].astype(str).tolist(),
                        mode="markers",
                        marker={
                            "size": 8,
                            "color": map_data[variable_column].tolist(),
                            "colorscale": "Blues",
                            "colorbar": {"title": variable_label},
                        },
                    )
                ]
            )
        elif chart_type == "scatter":
            scatter_data = _sample_frame(data, MAX_SCATTER_POINTS)
            fig = go.Figure(
                data=[
                    go.Scatter(
                        x=scatter_data["LATITUDE"].tolist(),
                        y=scatter_data[variable_column].tolist(),
                        text=scatter_data["region"].astype(str).tolist(),
                        mode="markers",
                        marker={"size": 8, "color": "#0284c7", "opacity": 0.7},
                    )
                ]
            )
        elif chart_type == "depth_profile":
            if aggregated.empty:
                return {}
            fig = go.Figure(
                data=[
                    go.Scatter(
                        x=aggregated[variable_column].tolist(),
                        y=aggregated["PRES"].tolist(),
                        mode="lines+markers",
                        line={"color": "#0284c7", "width": 3},
                        marker={"size": 7},
                    )
                ]
            )
            fig.update_yaxes(autorange="reversed")
        else:
            fig = go.Figure(
                data=[
                    go.Bar(
                        x=["Result"],
                        y=[result["summary_value"]],
                        marker_color="#0284c7",
                    )
                ]
            )

        _apply_layout(fig, variable_label, chart_type)
        return _serialize_figure(fig)
    except Exception:
        return {}


def _bar_x_column(aggregated: Any, variable_column: str) -> str:
    if "region" in aggregated.columns:
        return "region"
    if "month_label" in aggregated.columns:
        return "month_label"
    if "label" in aggregated.columns:
        return "label"
    for column in aggregated.columns:
        if column != variable_column:
            return column
    return aggregated.columns[0]


def _apply_layout(fig: Any, variable_label: str, chart_type: str) -> None:
    fig.update_layout(
        margin=dict(l=24, r=24, t=56, b=24),
        height=380,
        paper_bgcolor="white",
        plot_bgcolor="white",
        font={"color": "#0f172a", "family": "Manrope, Segoe UI, sans-serif"},
    )
    if chart_type == "line":
        fig.update_layout(title=f"{variable_label} Monthly Trend")
        fig.update_xaxes(title="Month")
        fig.update_yaxes(title=variable_label)
    elif chart_type == "bar":
        fig.update_layout(title=f"{variable_label} Comparison")
        fig.update_yaxes(title=variable_label)
    if chart_type == "geo_scatter":
        fig.update_layout(title=f"{variable_label} Spatial Map")
        fig.update_geos(
            showland=True,
            landcolor="#f8fafc",
            showcountries=True,
            countrycolor="#cbd5e1",
            showocean=True,
            oceancolor="#e0f2fe",
        )
    elif chart_type == "histogram":
        fig.update_layout(title=f"{variable_label} Distribution")
        fig.update_xaxes(title=variable_label)
        fig.update_yaxes(title="Count")
    elif chart_type == "scatter":
        fig.update_layout(title=f"{variable_label} vs Latitude")
        fig.update_xaxes(title="Latitude")
        fig.update_yaxes(title=variable_label)
    elif chart_type == "depth_profile":
        fig.update_layout(title=f"{variable_label} Depth Profile")
        fig.update_xaxes(title=variable_label)
        fig.update_yaxes(title="Pressure")


def _serialize_figure(fig: Any) -> dict[str, Any]:
    payload = json.loads(fig.to_json())
    layout = payload.get("layout", {})
    layout.pop("template", None)
    payload["layout"] = layout
    return payload


def _sample_frame(frame: Any, max_points: int) -> Any:
    if len(frame) <= max_points:
        return frame
    return frame.sample(n=max_points, random_state=42).sort_index()
