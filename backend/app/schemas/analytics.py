from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


OperationType = Literal[
    "describe",
    "count",
    "sum",
    "mean",
    "median",
    "min",
    "max",
    "group_by",
    "sort",
    "filter",
    "top_n",
    "value_counts",
    "correlation",
    "missing_values",
    "duplicates",
    "time_series",
    "histogram",
]


class FilterSpec(BaseModel):
    column: str
    operator: Literal["eq", "ne", "gt", "gte", "lt", "lte", "contains", "in"] = "eq"
    value: Any = None


class AnalyticsOperation(BaseModel):
    operation: OperationType
    column: Optional[str] = None
    columns: list[str] = Field(default_factory=list)
    group_by: Optional[str] = None
    agg: Optional[Literal["count", "sum", "mean", "median", "min", "max"]] = None
    filters: list[FilterSpec] = Field(default_factory=list)
    sort_by: Optional[str] = None
    sort_order: Literal["asc", "desc"] = "desc"
    limit: int = Field(default=10, ge=1, le=100)
    time_column: Optional[str] = None
    interval: Literal["day", "week", "month", "quarter", "year"] = "month"
    bins: int = Field(default=10, ge=2, le=50)
    chart_type: Optional[str] = None

    @field_validator("columns", mode="before")
    @classmethod
    def coerce_columns(cls, v):
        if v is None:
            return []
        return v


class AnalyticsQueryRequest(BaseModel):
    dataset_id: str
    question: str = Field(min_length=1, max_length=1000)


class ChartSpec(BaseModel):
    type: str
    title: str
    x_key: Optional[str] = None
    y_keys: list[str] = Field(default_factory=list)
    data: list[dict[str, Any]] = Field(default_factory=list)
    description: Optional[str] = None


class AnalyticsResult(BaseModel):
    query_id: str
    dataset_id: str
    question: str
    operation: dict[str, Any]
    answer: str
    explanation: str
    computed_facts: list[str] = Field(default_factory=list)
    ai_interpretation: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    table: dict[str, Any] = Field(default_factory=dict)
    chart: Optional[ChartSpec] = None
    alternative_charts: list[str] = Field(default_factory=list)
    created_at: datetime
    source: Literal["llm", "local", "hybrid"] = "local"


class QueryHistoryItem(BaseModel):
    id: str
    dataset_id: str
    dataset_name: Optional[str] = None
    question: str
    answer: str = ""
    status: str
    chart_type: Optional[str] = None
    created_at: datetime
