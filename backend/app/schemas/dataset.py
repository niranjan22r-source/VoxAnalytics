from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class ColumnProfile(BaseModel):
    name: str
    dtype: str
    inferred_type: str
    non_null: int
    missing: int
    unique: int
    sample_values: list[Any] = Field(default_factory=list)
    stats: dict[str, Any] = Field(default_factory=dict)


class DatasetProfile(BaseModel):
    row_count: int
    column_count: int
    missing_values_total: int
    duplicate_rows: int
    numeric_columns: list[str] = Field(default_factory=list)
    categorical_columns: list[str] = Field(default_factory=list)
    date_columns: list[str] = Field(default_factory=list)
    columns: list[ColumnProfile] = Field(default_factory=list)


class DatasetOut(BaseModel):
    id: str
    name: str
    original_filename: str
    file_type: str
    file_size: int
    row_count: int
    column_count: int
    columns: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DatasetDetail(DatasetOut):
    profile: DatasetProfile


class DatasetPreview(BaseModel):
    dataset_id: str
    columns: list[str]
    rows: list[dict[str, Any]]
    total_rows: int
    preview_rows: int
