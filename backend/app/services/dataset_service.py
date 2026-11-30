import io
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.core.models import Dataset

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
MAX_ROWS = 200000
MAX_COLUMNS = 200


def _safe_name(filename: str) -> str:
    name = Path(filename or "dataset").name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")
    return name or "dataset"


def _ext(filename: str) -> str:
    return Path(filename).suffix.lower()


def _read_dataframe(path: Path, ext: str) -> pd.DataFrame:
    try:
        if ext == ".csv":
            # Try utf-8 then fallback
            try:
                df = pd.read_csv(path)
            except UnicodeDecodeError:
                df = pd.read_csv(path, encoding="latin-1")
        elif ext == ".xlsx":
            df = pd.read_excel(path, engine="openpyxl")
        elif ext == ".xls":
            df = pd.read_excel(path, engine="xlrd")
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not parse file: {e}")
    if df.empty:
        raise HTTPException(status_code=400, detail="Uploaded dataset is empty.")
    if len(df) > MAX_ROWS:
        raise HTTPException(status_code=400, detail=f"Dataset has too many rows ({len(df)}). Maximum allowed is {MAX_ROWS}.")
    if len(df.columns) > MAX_COLUMNS:
        raise HTTPException(status_code=400, detail=f"Dataset has too many columns ({len(df.columns)}). Maximum allowed is {MAX_COLUMNS}.")
    # Normalize column names
    df.columns = [str(c).strip() for c in df.columns]
    # Ensure unique column names
    seen = {}
    new_cols = []
    for c in df.columns:
        base = c or "column"
        if base in seen:
            seen[base] += 1
            new_cols.append(f"{base}_{seen[base]}")
        else:
            seen[base] = 0
            new_cols.append(base)
    df.columns = new_cols
    # Normalize whitespace-only values to NaN
    obj_cols = df.select_dtypes(include=["object", "string"]).columns
    for c in obj_cols:
        df[c] = df[c].apply(lambda v: v.strip() if isinstance(v, str) else v)
    df = df.replace(r"^\s*$", np.nan, regex=True)
    return df


def _coerce_dates(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            continue
        if df[col].dtype == object or pd.api.types.is_string_dtype(df[col]):
            sample = df[col].dropna().astype(str).head(20)
            if sample.empty:
                continue
            # Heuristic: looks like date
            date_like = sample.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}").mean()
            if date_like >= 0.7:
                parsed = pd.to_datetime(df[col], errors="coerce", utc=False)
                if parsed.notna().mean() >= 0.7:
                    df[col] = parsed
    return df


def infer_column_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "date"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    # try numeric coercion
    non_null = series.dropna()
    if not non_null.empty:
        coerced = pd.to_numeric(non_null, errors="coerce")
        if coerced.notna().mean() > 0.95:
            return "numeric"
    nunique = non_null.nunique()
    if nunique <= max(20, int(len(series) * 0.05)):
        return "categorical"
    return "text"


def _clean_value(v: Any):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except Exception:
        pass
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        f = float(v)
        if np.isnan(f) or np.isinf(f):
            return None
        return f
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, (np.ndarray, list, tuple)):
        return [_clean_value(x) for x in v]
    return v


def dataframe_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    records = df.where(pd.notnull(df), None).to_dict(orient="records")
    return [{k: _clean_value(v) for k, v in row.items()} for row in records]


def build_profile(df: pd.DataFrame) -> dict[str, Any]:
    df = _coerce_dates(df)
    columns = []
    numeric_columns = []
    categorical_columns = []
    date_columns = []
    missing_total = 0

    for col in df.columns:
        series = df[col]
        missing = int(series.isna().sum())
        missing_total += missing
        non_null = int(series.notna().sum())
        unique = int(series.nunique(dropna=True))
        inferred = infer_column_type(series)
        dtype = str(series.dtype)
        sample_values = [_clean_value(v) for v in series.dropna().head(3).tolist()]
        stats: dict[str, Any] = {}

        if inferred == "numeric":
            numeric_columns.append(col)
            coerced = pd.to_numeric(series, errors="coerce")
            desc = coerced.describe()
            stats = {
                "min": _clean_value(desc.get("min")),
                "max": _clean_value(desc.get("max")),
                "mean": _clean_value(round(float(desc.get("mean")), 4)) if pd.notna(desc.get("mean")) else None,
                "median": _clean_value(coerced.median()),
                "std": _clean_value(round(float(desc.get("std")), 4)) if pd.notna(desc.get("std")) else None,
            }
        elif inferred == "date":
            date_columns.append(col)
            parsed = pd.to_datetime(series, errors="coerce")
            stats = {
                "min": _clean_value(parsed.min()),
                "max": _clean_value(parsed.max()),
            }
        else:
            categorical_columns.append(col)
            top = series.dropna().astype(str).value_counts().head(3)
            stats = {
                "top_values": [{"value": k, "count": int(v)} for k, v in top.items()],
            }

        columns.append({
            "name": col,
            "dtype": dtype,
            "inferred_type": inferred,
            "non_null": non_null,
            "missing": missing,
            "unique": unique,
            "sample_values": sample_values,
            "stats": stats,
        })

    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "missing_values_total": int(missing_total),
        "duplicate_rows": int(df.duplicated().sum()),
        "numeric_columns": numeric_columns,
        "categorical_columns": categorical_columns,
        "date_columns": date_columns,
        "columns": columns,
    }


def get_dataset_or_404(db: Session, dataset_id: str) -> Dataset:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return ds


def get_dataset_path(ds: Dataset) -> Path:
    return Path(settings.upload_dir) / ds.stored_filename


def load_dataset_dataframe(ds: Dataset) -> pd.DataFrame:
    path = get_dataset_path(ds)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Dataset file is missing from storage.")
    df = _read_dataframe(path, _ext(ds.stored_filename))
    return _coerce_dates(df)


async def upload_dataset(db: Session, file: UploadFile) -> Dataset:
    filename = _safe_name(file.filename or "")
    ext = _ext(filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file type. Please upload a CSV, XLSX, or XLS file.")

    content = await file.read()
    size = len(content)
    if size == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if size > settings.max_upload_bytes:
        raise HTTPException(status_code=400, detail=f"File too large. Maximum size is {settings.max_upload_mb} MB.")

    dataset_id = f"ds_{uuid.uuid4().hex[:12]}"
    stored_filename = f"{dataset_id}{ext}"
    dest = Path(settings.upload_dir) / stored_filename
    dest.write_bytes(content)

    try:
        df = _read_dataframe(dest, ext)
        df = _coerce_dates(df)
        profile = build_profile(df)
    except Exception:
        dest.unlink(missing_ok=True)
        raise

    ds = Dataset(
        id=dataset_id,
        name=Path(filename).stem.replace("_", " ").strip() or "Dataset",
        original_filename=filename,
        stored_filename=stored_filename,
        file_type=ext.lstrip("."),
        file_size=size,
        row_count=profile["row_count"],
        column_count=profile["column_count"],
        columns=[c["name"] for c in profile["columns"]],
        profile=profile,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return ds


def list_datasets(db: Session) -> list[Dataset]:
    return db.query(Dataset).order_by(Dataset.created_at.desc()).all()


def delete_dataset(db: Session, dataset_id: str) -> None:
    ds = get_dataset_or_404(db, dataset_id)
    path = get_dataset_path(ds)
    db.delete(ds)
    db.commit()
    if path.exists():
        path.unlink()


def get_preview(ds: Dataset, limit: int = 20) -> dict[str, Any]:
    df = load_dataset_dataframe(ds)
    limit = max(1, min(limit, 100))
    preview_df = df.head(limit)
    rows = dataframe_to_records(preview_df)
    return {
        "dataset_id": ds.id,
        "columns": list(df.columns),
        "rows": rows,
        "total_rows": int(len(df)),
        "preview_rows": len(rows),
    }
