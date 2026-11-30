from typing import Any, Optional
from pydantic import BaseModel, Field


class ReportExportRequest(BaseModel):
    query_id: Optional[str] = None
    dataset_id: Optional[str] = None
    format: str = Field(pattern="^(csv|pdf)$")
    title: Optional[str] = None
    include_chart: bool = True
    chart_image: Optional[str] = None  # data URL from frontend, for PDF embedding


class DatasetSummaryExportRequest(BaseModel):
    dataset_id: str
    format: str = Field(default="csv", pattern="^(csv)$")
