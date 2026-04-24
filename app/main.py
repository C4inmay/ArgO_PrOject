from __future__ import annotations

import io
import json
from datetime import UTC, datetime, timedelta
from threading import Lock
from uuid import uuid4

import pandas as pd
import plotly.graph_objects as go
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.argo_loader import DEFAULT_DEPTH_RANGE, DEFAULT_LAT_RANGE, DEFAULT_LON_RANGE, fetch_data, get_float_positions
from app.data_engine import filter_dataset, get_report_data, process_query
from app.explanation import generate_text
from app.history import clear_history, get_history, push_message
from app.insight_engine import compute_insights, generate_insight_text
from app.llm import generate_response, is_conversational_query
from app.models import ChatMessage, ClearResponse, DownloadRequest, ParsedQuery, QueryRequest, QueryResponse
from app.parser import parse_query
from app.visualization import create_chart

app = FastAPI(title="FloatChat API", version="1.0.0")
PREPARED_DOWNLOAD_TTL = timedelta(minutes=15)
_prepared_downloads: dict[str, dict[str, object]] = {}
_prepared_downloads_lock = Lock()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/query", response_model=QueryResponse)
def query_system(payload: QueryRequest) -> QueryResponse:
    user_query = payload.query.strip()
    if not user_query:
        raise HTTPException(status_code=400, detail="Query must not be empty.")

    push_message(ChatMessage(role="user", text=user_query))

    if is_conversational_query(user_query):
        text_answer = generate_response(user_query)
        assistant_message = ChatMessage(role="assistant", text=text_answer, insight=None, chart={})
        push_message(assistant_message)
        return QueryResponse(text_answer=text_answer, insight=None, chart={}, query={})

    parsed: dict[str, object] = {}
    chart: dict[str, object] = {}
    insight_text: str | None = None

    try:
        parsed = parse_query(user_query)
        result = process_query(parsed, user_query)
        if result["record_count"] == 0:
            text_answer = result.get("message") or "No data available for the requested filters."
            chart = {}
            insight_text = "No sufficient data to generate insights"
        else:
            chart = create_chart(result, parsed, user_query) or {}
            text_answer = generate_text(result, parsed, user_query)
            insights = compute_insights(
                result["data"],
                result["column"],
                parsed=parsed,
                aggregated=result.get("aggregated"),
            )
            insight_text = generate_insight_text(
                insights,
                result["column"],
                parsed=parsed,
            )
            if insight_text and insight_text != "No sufficient data to generate insights":
                text_answer = f"{text_answer}\n\nInsight: {insight_text}"
    except Exception:
        parsed = ParsedQuery().model_dump()
        text_answer = "Unable to process this request right now. Please try again."
        chart = {}
        insight_text = "No sufficient data to generate insights"

    assistant_message = ChatMessage(role="assistant", text=text_answer, insight=insight_text, chart=chart)
    push_message(assistant_message)

    return QueryResponse(text_answer=text_answer, insight=insight_text, chart=chart, query=parsed)


@app.get("/history", response_model=list[ChatMessage])
def history() -> list[ChatMessage]:
    return get_history()


@app.post("/clear", response_model=ClearResponse)
def clear() -> ClearResponse:
    clear_history()
    return ClearResponse(status="cleared")


@app.get("/data-summary")
def data_summary() -> dict[str, object]:
    try:
        frame = get_report_data()
        if frame.empty:
            return {
                "summary": {
                    "total_rows": 0,
                    "time_range": None,
                    "depth_range": None,
                    "regions_count": 0,
                },
                "charts": {},
                "info": {
                    "source": "Argo floats",
                    "description": "No data is currently available in the local Argo analytics cache.",
                },
            }

        monthly = (
            frame.assign(month_bucket=frame["TIME"].dt.to_period("M").astype(str))
            .groupby("month_bucket", as_index=False)[["TEMP", "PSAL"]]
            .mean()
        )

        return {
            "summary": {
                "total_rows": int(len(frame)),
                "time_range": {
                    "start": frame["TIME"].min().isoformat(),
                    "end": frame["TIME"].max().isoformat(),
                },
                "depth_range": {
                    "min": float(frame["PRES"].min()),
                    "max": float(frame["PRES"].max()),
                },
                "regions_count": int(frame["region"].nunique()),
            },
            "charts": {
                "temperature_distribution": create_chart(
                    _report_result(frame, "TEMP", "distribution"),
                    {"variable": "TEMP", "intent": "distribution"},
                ),
                "salinity_distribution": create_chart(
                    _report_result(frame, "PSAL", "distribution"),
                    {"variable": "PSAL", "intent": "distribution"},
                ),
                "monthly_trends": _serialize_figure(_build_monthly_trend_figure(monthly)),
            },
            "info": {
                "source": "Argo floats",
                "description": "Profiles from Argo floats provide temperature, salinity, depth, and position measurements used for ocean state analytics.",
            },
        }
    except Exception:
        return {
            "summary": {
                "total_rows": 0,
                "time_range": None,
                "depth_range": None,
                "regions_count": 0,
            },
            "charts": {},
            "info": {
                "source": "Argo floats",
                "description": "The data summary is temporarily unavailable.",
            },
        }


@app.post("/download")
def download_data(payload: DownloadRequest) -> StreamingResponse:
    prepared = _prepare_download_export(payload)
    return _build_download_response(prepared)


@app.post("/download/prepare")
def prepare_download(payload: DownloadRequest) -> dict[str, object]:
    try:
        prepared = _prepare_download_export(payload)
        return {
            "download_id": prepared["download_id"],
            "file_name": prepared["file_name"],
            "record_count": prepared["record_count"],
            "format": prepared["format"],
            "size_bytes": prepared["size_bytes"],
            "status": "Data prepared. Ready to download.",
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Unable to prepare the requested download.") from exc


@app.get("/download/{download_id}")
def download_prepared_data(download_id: str) -> StreamingResponse:
    prepared = _get_prepared_download(download_id)
    if prepared is None:
        raise HTTPException(status_code=404, detail="Prepared download not found or expired.")
    return _build_download_response(prepared)


@app.get("/argo-floats")
def argo_floats() -> list[dict[str, float | str]]:
    try:
        return get_float_positions()
    except Exception:
        return []


def _report_result(frame: pd.DataFrame, variable: str, intent: str) -> dict[str, object]:
    return {
        "data": frame,
        "aggregated": frame,
        "summary_value": float(frame[variable].dropna().mean()) if not frame.empty else None,
        "variable": variable,
        "column": variable,
        "intent": intent,
        "chart_type": "histogram",
        "record_count": int(len(frame)),
        "fetch_context": {},
        "fallback_note": None,
        "message": None,
    }


def _build_monthly_trend_figure(monthly: pd.DataFrame) -> go.Figure:
    figure = go.Figure(
        data=[
            go.Scatter(
                x=monthly["month_bucket"].tolist(),
                y=monthly["TEMP"].tolist(),
                mode="lines+markers",
                name="Temperature",
                line={"color": "#0284c7", "width": 3},
            ),
            go.Scatter(
                x=monthly["month_bucket"].tolist(),
                y=monthly["PSAL"].tolist(),
                mode="lines+markers",
                name="Salinity",
                line={"color": "#0f766e", "width": 3},
                yaxis="y2",
            ),
        ]
    )
    figure.update_layout(
        margin=dict(l=24, r=24, t=56, b=24),
        height=380,
        paper_bgcolor="white",
        plot_bgcolor="white",
        font={"color": "#0f172a", "family": "Manrope, Segoe UI, sans-serif"},
        title="Monthly Temperature and Salinity Trends",
        xaxis={"title": "Month"},
        yaxis={"title": "Temperature"},
        yaxis2={"title": "Salinity", "overlaying": "y", "side": "right"},
        legend={"orientation": "h", "y": 1.1},
    )
    return figure


def _serialize_figure(fig: go.Figure) -> dict[str, object]:
    payload = json.loads(fig.to_json())
    layout = payload.get("layout", {})
    layout.pop("template", None)
    payload["layout"] = layout
    return payload


def _prepare_download_export(payload: DownloadRequest) -> dict[str, object]:
    lat_range = payload.lat_range or list(DEFAULT_LAT_RANGE)
    lon_range = payload.lon_range or list(DEFAULT_LON_RANGE)
    depth_range = payload.depth_range or list(DEFAULT_DEPTH_RANGE)
    dataset = _resolve_download_dataset(lat_range, lon_range, depth_range)
    filtered = filter_dataset(
        dataset,
        start_date=payload.start_date,
        end_date=payload.end_date,
        lat_range=payload.lat_range,
        lon_range=payload.lon_range,
        depth_range=payload.depth_range,
    )

    if filtered.empty:
        raise HTTPException(status_code=404, detail="No data available for the selected filters.")

    if payload.format == "netcdf":
        export_frame = filtered.copy()
        export_frame["TIME"] = export_frame["TIME"].astype("datetime64[ns]")
        file_bytes = export_frame.set_index("TIME").to_xarray().to_netcdf()
        media_type = "application/x-netcdf"
        file_name = "argo_download.nc"
    else:
        csv_buffer = io.StringIO()
        filtered.to_csv(csv_buffer, index=False)
        file_bytes = csv_buffer.getvalue().encode("utf-8")
        media_type = "text/csv"
        file_name = "argo_download.csv"

    download_id = uuid4().hex
    prepared = {
        "download_id": download_id,
        "content": file_bytes,
        "media_type": media_type,
        "file_name": file_name,
        "record_count": int(len(filtered)),
        "format": payload.format,
        "size_bytes": len(file_bytes),
        "created_at": datetime.now(UTC),
    }
    _store_prepared_download(prepared)
    return prepared


def _resolve_download_dataset(
    lat_range: list[float],
    lon_range: list[float],
    depth_range: list[float],
) -> pd.DataFrame:
    if (
        lat_range[0] >= DEFAULT_LAT_RANGE[0]
        and lat_range[1] <= DEFAULT_LAT_RANGE[1]
        and lon_range[0] >= DEFAULT_LON_RANGE[0]
        and lon_range[1] <= DEFAULT_LON_RANGE[1]
        and depth_range[0] >= DEFAULT_DEPTH_RANGE[0]
        and depth_range[1] <= DEFAULT_DEPTH_RANGE[1]
    ):
        return get_report_data()
    return fetch_data(lat_range, lon_range, depth_range)


def _store_prepared_download(prepared: dict[str, object]) -> None:
    cutoff = datetime.now(UTC) - PREPARED_DOWNLOAD_TTL
    with _prepared_downloads_lock:
        expired_ids = [
            download_id
            for download_id, item in _prepared_downloads.items()
            if item["created_at"] < cutoff
        ]
        for download_id in expired_ids:
            _prepared_downloads.pop(download_id, None)
        _prepared_downloads[prepared["download_id"]] = prepared


def _get_prepared_download(download_id: str) -> dict[str, object] | None:
    cutoff = datetime.now(UTC) - PREPARED_DOWNLOAD_TTL
    with _prepared_downloads_lock:
        prepared = _prepared_downloads.get(download_id)
        if prepared is None:
            return None
        if prepared["created_at"] < cutoff:
            _prepared_downloads.pop(download_id, None)
            return None
        return prepared


def _build_download_response(prepared: dict[str, object]) -> StreamingResponse:
    return StreamingResponse(
        io.BytesIO(prepared["content"]),
        media_type=str(prepared["media_type"]),
        headers={"Content-Disposition": f'attachment; filename="{prepared["file_name"]}"'},
    )
