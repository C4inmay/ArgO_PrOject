from typing import Any, Literal

from pydantic import BaseModel, Field


class ParsedQuery(BaseModel):
    variable: str | None = None
    intent: str | None = None
    regions: list[str] = Field(default_factory=list)
    month: int | None = None
    months: list[int] = Field(default_factory=list)
    year: int | None = None
    depth: float | None = None
    lat_range: list[float] = Field(default_factory=list)
    lon_range: list[float] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)


class QueryRequest(BaseModel):
    query: str


class QueryResponse(BaseModel):
    text_answer: str
    insight: str | None = None
    chart: dict[str, Any] | None = None
    query: ParsedQuery


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str
    insight: str | None = None
    chart: dict[str, Any] | None = None


class ClearResponse(BaseModel):
    status: str


class DownloadRequest(BaseModel):
    start_date: str | None = None
    end_date: str | None = None
    lat_range: list[float] = Field(default_factory=list)
    lon_range: list[float] = Field(default_factory=list)
    depth_range: list[float] = Field(default_factory=list)
    format: Literal["csv", "netcdf"] = "csv"
