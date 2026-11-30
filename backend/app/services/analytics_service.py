import logging
import re
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.models import QueryHistory
from app.schemas.analytics import AnalyticsOperation, AnalyticsResult, ChartSpec
from app.services import dataset_service, llm_service

logger = logging.getLogger(__name__)

SUPPORTED_OPS = {
    "describe", "count", "sum", "mean", "median", "min", "max",
    "group_by", "sort", "filter", "top_n", "value_counts",
    "correlation", "missing_values", "duplicates", "time_series", "histogram",
}


def _now():
    return datetime.now(timezone.utc)


def _clean(v: Any):
    return dataset_service._clean_value(v)


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return dataset_service.dataframe_to_records(df)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def _find_column(df: pd.DataFrame, *hints: str) -> str | None:
    cols = list(df.columns)
    norm_map = {_norm(c): c for c in cols}
    # exact normalized
    for h in hints:
        hn = _norm(h)
        if hn in norm_map:
            return norm_map[hn]
    # contains
    for h in hints:
        hn = _norm(h)
        for nc, orig in norm_map.items():
            if hn and (hn in nc or nc in hn):
                return orig
    return None


def _numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) or dataset_service.infer_column_type(df[c]) == "numeric"]


def _date_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c]) or dataset_service.infer_column_type(df[c]) == "date"]


def _categorical_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in _numeric_columns(df) and c not in _date_columns(df)]


def build_schema_context(df: pd.DataFrame) -> dict[str, Any]:
    profile = dataset_service.build_profile(df)
    return {
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns": [{"name": c["name"], "type": c["inferred_type"], "dtype": c["dtype"]} for c in profile["columns"]],
        "numeric_columns": profile["numeric_columns"],
        "categorical_columns": profile["categorical_columns"],
        "date_columns": profile["date_columns"],
    }


def _pick_metric_column(df: pd.DataFrame, question: str) -> str | None:
    q = _norm(question)
    nums = _numeric_columns(df)
    if not nums:
        return None
    # direct name mention
    for c in nums:
        if _norm(c) in q:
            return c
    # synonym mapping
    synonyms = {
        "sales": ["sales", "revenue", "amount", "total sales", "total revenue"],
        "revenue": ["revenue", "sales", "amount"],
        "profit": ["profit", "margin"],
        "price": ["price", "cost", "unit price"],
        "quantity": ["quantity", "qty", "units", "count", "volume"],
        "order": ["order", "orders"],
    }
    for c in nums:
        cn = _norm(c)
        for key, syns in synonyms.items():
            if key in cn and any(s in q for s in syns):
                return c
    # common defaults
    for preferred in ["revenue", "sales", "amount", "total", "price", "profit", "units", "quantity", "count"]:
        for c in nums:
            if preferred in _norm(c):
                return c
    return nums[0]


def _pick_group_column(df: pd.DataFrame, question: str) -> str | None:
    q = _norm(question)
    cats = _categorical_columns(df)
    for c in cats:
        if _norm(c) in q or any(tok in q for tok in _norm(c).split()):
            # avoid matching very generic short tokens
            if len(_norm(c)) >= 3:
                return c
    # common by/ per patterns
    m = re.search(r"\b(?:by|per|for each|across)\s+([a-z0-9 _-]+)", question.lower())
    if m:
        hint = m.group(1).strip()
        for c in cats:
            if _norm(c) in _norm(hint) or _norm(hint) in _norm(c):
                return c
    return cats[0] if cats else None


def _pick_date_column(df: pd.DataFrame, question: str) -> str | None:
    q = _norm(question)
    dates = _date_columns(df)
    for c in dates:
        if _norm(c) in q:
            return c
    for preferred in ["date", "month", "year", "time", "created", "order date"]:
        for c in dates:
            if preferred in _norm(c):
                return c
    return dates[0] if dates else None


def interpret_locally(question: str, df: pd.DataFrame) -> AnalyticsOperation:
    q = question.lower().strip()
    qn = _norm(question)
    nums = _numeric_columns(df)
    cats = _categorical_columns(df)
    dates = _date_columns(df)

    # missing values
    if "missing" in qn or "null" in qn or "nan" in qn:
        return AnalyticsOperation(operation="missing_values")

    # duplicates
    if "duplicate" in qn:
        return AnalyticsOperation(operation="duplicates")

    # correlation
    if "correl" in qn or "relationship between" in qn:
        mentioned = [c for c in nums if _norm(c) in qn]
        if len(mentioned) >= 2:
            return AnalyticsOperation(operation="correlation", columns=mentioned[:2])
        return AnalyticsOperation(operation="correlation", columns=nums[:2])

    # describe / summary
    if any(k in qn for k in ["describe", "summary", "overview", "statistics", "stats", "summarize", "explain this dataset"]):
        return AnalyticsOperation(operation="describe")

    # distribution / histogram
    if "distribution" in qn or "histogram" in qn or "spread" in qn:
        col = _pick_metric_column(df, question) or (nums[0] if nums else None)
        return AnalyticsOperation(operation="histogram", column=col, bins=10)

    # time series / trend / monthly
    if any(k in qn for k in ["trend", "over time", "monthly", "yearly", "quarterly", "weekly", "daily", "time series"]):
        tcol = _pick_date_column(df, question)
        mcol = _pick_metric_column(df, question)
        interval = "month"
        if "daily" in qn or "day" in qn:
            interval = "day"
        elif "weekly" in qn or "week" in qn:
            interval = "week"
        elif "quarter" in qn:
            interval = "quarter"
        elif "year" in qn:
            interval = "year"
        agg = "count" if (not mcol or "how many" in qn or "count" in qn) else "sum"
        return AnalyticsOperation(operation="time_series", time_column=tcol, column=mcol, agg=agg, interval=interval)

    # top n
    m_top = re.search(r"top\s+(\d+)", qn)
    if "top" in qn or "highest" in qn or "best" in qn or "lowest" in qn or "bottom" in qn:
        limit = int(m_top.group(1)) if m_top else (1 if any(k in qn for k in ["highest", "best", "most", "lowest", "least"]) else 10)
        ascending = any(k in qn for k in ["lowest", "bottom", "least", "smallest"])
        group_col = _pick_group_column(df, question)
        metric = _pick_metric_column(df, question)
        # if question is "which region has highest sales" - group by region
        if group_col and (metric or "count" in qn):
            agg = "count" if ("count" in qn or "how many" in qn) else "sum"
            return AnalyticsOperation(operation="group_by", group_by=group_col, column=metric, agg=agg, sort_by=metric or "count", sort_order="asc" if ascending else "desc", limit=limit)
        # simple top_n by value
        if metric:
            return AnalyticsOperation(operation="top_n", column=metric, sort_order="asc" if ascending else "desc", limit=limit)

    # value counts / count by / how many per
    if "how many" in qn or "count by" in qn or "number of" in qn or ("count" in qn and any(k in qn for k in ["by", "per", "each"])):
        group_col = _pick_group_column(df, question)
        if group_col:
            return AnalyticsOperation(operation="value_counts", column=group_col, limit=20)
        return AnalyticsOperation(operation="count")

    # compare / by / group
    if any(k in qn for k in ["compare", "by ", "per ", "breakdown", "split by", "group"]):
        group_col = _pick_group_column(df, question)
        metric = _pick_metric_column(df, question)
        agg = "sum"
        if "average" in qn or "mean" in qn:
            agg = "mean"
        elif "count" in qn or "how many" in qn:
            agg = "count"
        elif "max" in qn:
            agg = "max"
        elif "min" in qn:
            agg = "min"
        if group_col:
            return AnalyticsOperation(operation="group_by", group_by=group_col, column=metric, agg=agg, sort_order="desc", limit=20)

    # aggregations
    agg_map = [
        ("average", "mean"), ("mean", "mean"), ("avg", "mean"),
        ("total", "sum"), ("sum", "sum"),
        ("maximum", "max"), ("max", "max"), ("highest value", "max"),
        ("minimum", "min"), ("min", "min"), ("lowest value", "min"),
        ("median", "median"),
        ("count", "count"),
    ]
    for key, op in agg_map:
        if key in qn:
            col = _pick_metric_column(df, question)
            if op == "count" and not any(_norm(c) in qn for c in df.columns):
                return AnalyticsOperation(operation="count")
            return AnalyticsOperation(operation=op, column=col)

    # fallback
    if nums:
        return AnalyticsOperation(operation="describe")
    return AnalyticsOperation(operation="count")

def validate_operation(op: AnalyticsOperation, df: pd.DataFrame) -> AnalyticsOperation:
    cols = set(df.columns)
    if op.operation not in SUPPORTED_OPS:
        raise HTTPException(status_code=400, detail=f"Unsupported operation: {op.operation}")

    def check_col(name: str | None, label: str = "Column"):
        if name and name not in cols:
            # try case-insensitive match
            lower_map = {c.lower(): c for c in df.columns}
            if name.lower() in lower_map:
                return lower_map[name.lower()]
            raise HTTPException(status_code=400, detail=f"{label} '{name}' was not found in the dataset.")
        return name

    op.column = check_col(op.column)
    op.group_by = check_col(op.group_by, "Group-by column")
    op.sort_by = check_col(op.sort_by, "Sort column")
    op.time_column = check_col(op.time_column, "Time column")
    cleaned_cols = []
    for c in op.columns:
        cc = check_col(c)
        if cc:
            cleaned_cols.append(cc)
    op.columns = cleaned_cols

    for f in op.filters:
        f.column = check_col(f.column, "Filter column") or f.column

    numeric_ops = {"sum", "mean", "median", "min", "max", "histogram"}
    if op.operation in numeric_ops and op.column:
        if op.column not in _numeric_columns(df) and dataset_service.infer_column_type(df[op.column]) != "numeric":
            # try coercion
            coerced = pd.to_numeric(df[op.column], errors="coerce")
            if coerced.notna().mean() < 0.5:
                raise HTTPException(status_code=400, detail=f"Column '{op.column}' is not numeric and cannot be used with {op.operation}.")
    if op.operation == "correlation":
        cols_to_check = op.columns or [c for c in [_pick_metric_column(df, "")] if c]
        for c in cols_to_check:
            if c not in _numeric_columns(df):
                raise HTTPException(status_code=400, detail=f"Column '{c}' must be numeric for correlation.")
    if op.operation == "time_series":
        if not op.time_column:
            op.time_column = _pick_date_column(df, "")
        if not op.time_column:
            raise HTTPException(status_code=400, detail="No date column found for time-series analysis.")
    if op.operation == "group_by":
        if not op.group_by:
            raise HTTPException(status_code=400, detail="Group-by operation requires a grouping column.")
        if not op.agg:
            op.agg = "sum" if op.column else "count"
    if op.operation == "top_n":
        if not op.column:
            op.column = _pick_metric_column(df, "")
        if not op.column:
            raise HTTPException(status_code=400, detail="Top-N requires a numeric or sortable column.")
    return op


def _apply_filters(df: pd.DataFrame, filters) -> pd.DataFrame:
    if not filters:
        return df
    mask = pd.Series([True] * len(df), index=df.index)
    for f in filters:
        if f.column not in df.columns:
            continue
        col = df[f.column]
        val = f.value
        op = f.operator
        try:
            if op == "eq":
                mask &= col.astype(str).str.lower() == str(val).lower() if not pd.api.types.is_numeric_dtype(col) else col == pd.to_numeric(val, errors="coerce")
            elif op == "ne":
                mask &= col.astype(str).str.lower() != str(val).lower() if not pd.api.types.is_numeric_dtype(col) else col != pd.to_numeric(val, errors="coerce")
            elif op == "gt":
                mask &= pd.to_numeric(col, errors="coerce") > float(val)
            elif op == "gte":
                mask &= pd.to_numeric(col, errors="coerce") >= float(val)
            elif op == "lt":
                mask &= pd.to_numeric(col, errors="coerce") < float(val)
            elif op == "lte":
                mask &= pd.to_numeric(col, errors="coerce") <= float(val)
            elif op == "contains":
                mask &= col.astype(str).str.lower().str.contains(str(val).lower(), na=False)
            elif op == "in":
                vals = val if isinstance(val, list) else [val]
                vals_lower = [str(v).lower() for v in vals]
                mask &= col.astype(str).str.lower().isin(vals_lower)
        except Exception:
            continue
    return df[mask]


def execute_operation(op: AnalyticsOperation, df: pd.DataFrame) -> dict[str, Any]:
    df = _apply_filters(df, op.filters)
    if df.empty:
        return {"type": "empty", "message": "No rows match the query.", "table": {"columns": [], "rows": []}, "metrics": {}}

    def scalar_result(label: str, value: Any, column: str | None = None):
        return {
            "type": "scalar",
            "label": label,
            "value": _clean(value),
            "column": column,
            "table": {"columns": ["metric", "value"], "rows": [{"metric": label, "value": _clean(value)}]},
            "metrics": {label: _clean(value)},
        }

    if op.operation == "count":
        if op.column:
            val = int(df[op.column].count())
            return scalar_result(f"Count of {op.column}", val, op.column)
        val = int(len(df))
        return scalar_result("Row count", val)

    if op.operation in {"sum", "mean", "median", "min", "max"}:
        col = op.column or _pick_metric_column(df, "")
        if not col:
            raise HTTPException(status_code=400, detail="No numeric column available for this operation.")
        series = pd.to_numeric(df[col], errors="coerce")
        func = getattr(series, op.operation)
        val = func()
        val = _clean(val)
        label = f"{op.operation.title()} of {col}"
        return scalar_result(label, val, col)

    if op.operation == "describe":
        desc = df.describe(include="all").transpose().reset_index().rename(columns={"index": "column"})
        # keep useful columns
        keep = [c for c in ["column", "count", "unique", "top", "freq", "mean", "std", "min", "25%", "50%", "75%", "max"] if c in desc.columns]
        desc = desc[keep]
        rows = _records(desc.head(50))
        profile = dataset_service.build_profile(df)
        return {
            "type": "table",
            "label": "Dataset summary",
            "table": {"columns": keep, "rows": rows},
            "metrics": {
                "rows": profile["row_count"],
                "columns": profile["column_count"],
                "missing_values": profile["missing_values_total"],
                "duplicate_rows": profile["duplicate_rows"],
            },
            "profile": profile,
        }

    if op.operation == "missing_values":
        missing = df.isna().sum().reset_index()
        missing.columns = ["column", "missing"]
        missing["missing_pct"] = (missing["missing"] / max(len(df), 1) * 100).round(2)
        missing = missing.sort_values("missing", ascending=False)
        rows = _records(missing)
        total = int(df.isna().sum().sum())
        return {
            "type": "table",
            "label": "Missing values",
            "table": {"columns": ["column", "missing", "missing_pct"], "rows": rows},
            "metrics": {"total_missing": total},
        }

    if op.operation == "duplicates":
        dup_count = int(df.duplicated().sum())
        dup_rows = df[df.duplicated(keep=False)].head(20)
        rows = _records(dup_rows)
        return {
            "type": "table",
            "label": "Duplicate rows",
            "table": {"columns": list(dup_rows.columns), "rows": rows},
            "metrics": {"duplicate_rows": dup_count},
        }

    if op.operation == "value_counts":
        col = op.column or ( _categorical_columns(df)[0] if _categorical_columns(df) else df.columns[0])
        vc = df[col].astype(str).replace({"nan": "Missing"}).value_counts().head(op.limit).reset_index()
        vc.columns = [col, "count"]
        rows = _records(vc)
        return {
            "type": "table",
            "label": f"Value counts for {col}",
            "table": {"columns": [col, "count"], "rows": rows},
            "metrics": {"unique_values": int(df[col].nunique(dropna=True))},
        }

    if op.operation == "group_by":
        group_col = op.group_by
        agg = op.agg or "sum"
        metric = op.column
        if agg == "count" or not metric:
            grouped = df.groupby(group_col, dropna=False).size().reset_index(name="count")
            value_col = "count"
        else:
            metric_series = pd.to_numeric(df[metric], errors="coerce")
            tmp = df[[group_col]].copy()
            tmp[metric] = metric_series
            grouped = tmp.groupby(group_col, dropna=False)[metric].agg(agg).reset_index(name=f"{agg}_{metric}")
            value_col = f"{agg}_{metric}"
        sort_col = op.sort_by if op.sort_by in grouped.columns else value_col
        grouped = grouped.sort_values(sort_col, ascending=(op.sort_order == "asc")).head(op.limit)
        grouped[group_col] = grouped[group_col].astype(str).replace({"nan": "Missing"})
        rows = _records(grouped)
        return {
            "type": "table",
            "label": f"{agg.title()} by {group_col}" + (f" ({metric})" if metric and agg != "count" else ""),
            "table": {"columns": list(grouped.columns), "rows": rows},
            "metrics": {"groups": int(grouped.shape[0])},
            "x": group_col,
            "y": value_col,
        }

    if op.operation == "sort":
        sort_col = op.sort_by or op.column or df.columns[0]
        ascending = op.sort_order == "asc"
        sorted_df = df.sort_values(sort_col, ascending=ascending).head(op.limit)
        rows = _records(sorted_df)
        return {
            "type": "table",
            "label": f"Sorted by {sort_col} ({'ascending' if ascending else 'descending'})",
            "table": {"columns": list(sorted_df.columns), "rows": rows},
            "metrics": {"rows": len(rows)},
        }

    if op.operation == "filter":
        rows = _records(df.head(op.limit))
        return {
            "type": "table",
            "label": "Filtered results",
            "table": {"columns": list(df.columns), "rows": rows},
            "metrics": {"matching_rows": int(len(df))},
        }

    if op.operation == "top_n":
        col = op.column or _pick_metric_column(df, "")
        if not col:
            raise HTTPException(status_code=400, detail="No column available for top-N.")
        work = df.copy()
        work[col] = pd.to_numeric(work[col], errors="coerce")
        ascending = op.sort_order == "asc"
        work = work.sort_values(col, ascending=ascending).head(op.limit)
        rows = _records(work)
        return {
            "type": "table",
            "label": f"Top {op.limit} by {col}",
            "table": {"columns": list(work.columns), "rows": rows},
            "metrics": {"rows": len(rows)},
            "x": _pick_group_column(df, "") or work.columns[0],
            "y": col,
        }

    if op.operation == "correlation":
        cols = op.columns if len(op.columns) >= 2 else _numeric_columns(df)[:5]
        cols = [c for c in cols if c in df.columns]
        if len(cols) < 2:
            raise HTTPException(status_code=400, detail="Need at least two numeric columns for correlation.")
        corr = df[cols].apply(pd.to_numeric, errors="coerce").corr().round(4)
        corr_reset = corr.reset_index().rename(columns={"index": "column"})
        rows = _records(corr_reset)
        # pair summary
        pairs = []
        for i, a in enumerate(cols):
            for b in cols[i + 1:]:
                val = corr.loc[a, b]
                pairs.append({"pair": f"{a} vs {b}", "correlation": _clean(val)})
        return {
            "type": "table",
            "label": "Correlation matrix",
            "table": {"columns": list(corr_reset.columns), "rows": rows},
            "metrics": {"pairs": pairs},
        }

    if op.operation == "time_series":
        tcol = op.time_column or _pick_date_column(df, "")
        if not tcol:
            raise HTTPException(status_code=400, detail="No date column found for time series.")
        work = df.copy()
        work[tcol] = pd.to_datetime(work[tcol], errors="coerce")
        work = work.dropna(subset=[tcol])
        if work.empty:
            raise HTTPException(status_code=400, detail="No valid dates found in the selected time column.")
        freq_map = {"day": "D", "week": "W", "month": "ME", "quarter": "QE", "year": "YE"}
        freq = freq_map.get(op.interval, "ME")
        work = work.set_index(tcol)
        agg = op.agg or ("sum" if op.column else "count")
        if agg == "count" or not op.column:
            series = work.resample(freq).size().rename("count")
            y_col = "count"
        else:
            work[op.column] = pd.to_numeric(work[op.column], errors="coerce")
            series = work[op.column].resample(freq).agg(agg).rename(f"{agg}_{op.column}")
            y_col = f"{agg}_{op.column}"
        out = series.reset_index()
        out[tcol] = out[tcol].dt.strftime("%Y-%m-%d")
        rows = _records(out)
        return {
            "type": "table",
            "label": f"{agg.title()} over time by {op.interval}",
            "table": {"columns": [tcol, y_col], "rows": rows},
            "metrics": {"points": len(rows)},
            "x": tcol,
            "y": y_col,
        }

    if op.operation == "histogram":
        col = op.column or _pick_metric_column(df, "")
        if not col:
            raise HTTPException(status_code=400, detail="No numeric column available for histogram.")
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if series.empty:
            raise HTTPException(status_code=400, detail=f"Column '{col}' has no numeric values.")
        counts, bins = np.histogram(series, bins=min(op.bins, max(2, int(series.nunique()))))
        rows = []
        for i in range(len(counts)):
            label = f"{bins[i]:.2f}-{bins[i+1]:.2f}"
            rows.append({"bin": label, "count": int(counts[i]), "range_start": float(bins[i]), "range_end": float(bins[i+1])})
        return {
            "type": "table",
            "label": f"Distribution of {col}",
            "table": {"columns": ["bin", "count"], "rows": rows},
            "metrics": {"bins": len(rows)},
            "x": "bin",
            "y": "count",
        }

    raise HTTPException(status_code=400, detail=f"Operation '{op.operation}' is not implemented.")

def recommend_chart(op: AnalyticsOperation, exec_result: dict[str, Any]) -> ChartSpec | None:
    if exec_result.get("type") == "empty":
        return None
    table = exec_result.get("table", {})
    rows = table.get("rows", [])
    cols = table.get("columns", [])
    if not rows or not cols:
        return None

    # explicit chart type hint
    hint = (op.chart_type or "").lower()

    if op.operation == "time_series":
        x = exec_result.get("x") or cols[0]
        y = exec_result.get("y") or (cols[1] if len(cols) > 1 else None)
        if y:
            return ChartSpec(type="line", title=exec_result.get("label", "Time series"), x_key=x, y_keys=[y], data=rows)
    if op.operation == "histogram":
        return ChartSpec(type="bar", title=exec_result.get("label", "Distribution"), x_key="bin", y_keys=["count"], data=rows)
    if op.operation in {"group_by", "value_counts", "top_n"}:
        x = exec_result.get("x") or cols[0]
        y = exec_result.get("y") or next((c for c in cols if c != x), None)
        if not y:
            return None
        data = rows[:20]
        chart_type = "bar"
        if hint in {"bar", "horizontal_bar", "pie", "donut", "line", "area"}:
            chart_type = hint
        elif op.operation == "value_counts" and len(data) <= 6:
            chart_type = "donut"
        elif len(data) > 8:
            chart_type = "horizontal_bar"
        return ChartSpec(type=chart_type, title=exec_result.get("label", "Comparison"), x_key=x, y_keys=[y], data=data)
    if op.operation == "correlation":
        # correlation heatmap not in recharts standard; show bar of pairs if available
        pairs = exec_result.get("metrics", {}).get("pairs", [])
        if pairs:
            return ChartSpec(type="bar", title="Correlation pairs", x_key="pair", y_keys=["correlation"], data=pairs)
        return None
    if op.operation == "missing_values":
        data = [r for r in rows if r.get("missing", 0) > 0][:20]
        if not data:
            data = rows[:20]
        return ChartSpec(type="horizontal_bar", title="Missing values by column", x_key="column", y_keys=["missing"], data=data)
    if op.operation in {"sum", "mean", "median", "min", "max", "count"} and exec_result.get("type") == "scalar":
        return ChartSpec(type="metric", title=exec_result.get("label", "Result"), x_key="metric", y_keys=["value"], data=table.get("rows", []))
    if op.operation in {"sort", "filter"}:
        # try to pick numeric y and first string x
        numeric_cols = [c for c in cols if any(isinstance(r.get(c), (int, float)) for r in rows[:5])]
        str_cols = [c for c in cols if c not in numeric_cols]
        if numeric_cols:
            x = str_cols[0] if str_cols else cols[0]
            y = numeric_cols[0]
            if x != y:
                return ChartSpec(type="bar", title=exec_result.get("label", "Results"), x_key=x, y_keys=[y], data=rows[:20])
    return None


def build_explanation(question: str, op: AnalyticsOperation, exec_result: dict[str, Any], df: pd.DataFrame) -> tuple[str, str, list[str], list[str], list[str]]:
    metrics = exec_result.get("metrics", {})
    label = exec_result.get("label", "Result")
    rtype = exec_result.get("type")
    facts: list[str] = []
    caveats: list[str] = []

    if rtype == "scalar":
        val = exec_result.get("value")
        col = exec_result.get("column")
        if isinstance(val, float):
            val_fmt = f"{val:,.4f}".rstrip("0").rstrip(".")
        elif isinstance(val, int):
            val_fmt = f"{val:,}"
        else:
            val_fmt = str(val)
        answer = f"{label}: {val_fmt}"
        facts.append(f"{label} is {val_fmt}.")
        if col:
            facts.append(f"Computed on column '{col}' over {len(df):,} rows after filters.")
    elif op.operation == "group_by":
        rows = exec_result.get("table", {}).get("rows", [])
        if rows:
            top = rows[0]
            x = exec_result.get("x")
            y = exec_result.get("y")
            answer = f"{label}. Top result: {top.get(x)} with {top.get(y)}."
            facts.append(f"Returned {len(rows)} groups sorted by {y} ({op.sort_order}).")
            facts.append(f"Top group: {top.get(x)} = {top.get(y)}.")
        else:
            answer = f"{label}. No grouped results found."
    elif op.operation == "time_series":
        rows = exec_result.get("table", {}).get("rows", [])
        y = exec_result.get("y")
        if rows:
            vals = [r.get(y) for r in rows if isinstance(r.get(y), (int, float))]
            if vals:
                peak_idx = int(np.argmax(vals))
                peak = rows[peak_idx]
                answer = f"{label}. Peak at {peak.get(exec_result.get('x'))} with {peak.get(y)}."
                facts.append(f"Generated {len(rows)} time points.")
                facts.append(f"Peak value: {peak.get(y)} at {peak.get(exec_result.get('x'))}.")
            else:
                answer = f"{label}. {len(rows)} time points returned."
        else:
            answer = "No time-series data available."
    elif op.operation == "missing_values":
        total = metrics.get("total_missing", 0)
        answer = f"The dataset contains {total:,} missing values in total."
        facts.append(f"Total missing values: {total:,}.")
        worst = exec_result.get("table", {}).get("rows", [])[:3]
        for r in worst:
            if r.get("missing", 0) > 0:
                facts.append(f"{r['column']}: {r['missing']} missing ({r.get('missing_pct', 0)}%).")
    elif op.operation == "duplicates":
        dups = metrics.get("duplicate_rows", 0)
        answer = f"The dataset contains {dups:,} duplicate rows."
        facts.append(f"Duplicate rows detected: {dups:,}.")
    elif op.operation == "correlation":
        pairs = metrics.get("pairs", [])
        if pairs:
            strongest = max(pairs, key=lambda p: abs(p.get("correlation") or 0))
            answer = f"Correlation computed for {len(pairs)} pair(s). Strongest: {strongest['pair']} ({strongest['correlation']})."
            for p in pairs:
                facts.append(f"{p['pair']}: {p['correlation']}")
        else:
            answer = "Correlation matrix computed."
    elif op.operation == "histogram":
        rows = exec_result.get("table", {}).get("rows", [])
        answer = f"{label} across {len(rows)} bins."
        facts.append(f"Histogram generated with {len(rows)} bins.")
    else:
        rows = exec_result.get("table", {}).get("rows", [])
        answer = f"{label}. Returned {len(rows)} row(s)."
        facts.append(f"Returned {len(rows)} rows.")

    if op.filters:
        facts.append(f"Applied {len(op.filters)} filter(s).")
    caveats.append("Results are computed from the uploaded dataset and may be affected by missing or inconsistent values.")
    explanation = answer
    if facts:
        explanation += " " + " ".join(facts[:3])
    interpretations = [f"The query was interpreted as '{op.operation}' on the selected dataset."]
    return answer, explanation, facts, interpretations, caveats

async def run_query(db: Session, dataset_id: str, question: str) -> AnalyticsResult:
    ds = dataset_service.get_dataset_or_404(db, dataset_id)
    df = dataset_service.load_dataset_dataframe(ds)
    schema = build_schema_context(df)

    source = "local"
    op: AnalyticsOperation | None = None
    llm_used = False

    # Try LLM interpretation
    if llm_service.is_configured():
        try:
            raw = await llm_service.interpret_query(question, schema)
            op = AnalyticsOperation(**raw)
            source = "llm"
            llm_used = True
        except Exception as e:
            logger.info("LLM interpretation failed, falling back to local: %s", e)

    if op is None:
        op = interpret_locally(question, df)
        source = "local"

    try:
        op = validate_operation(op, df)
    except HTTPException:
        # If LLM produced invalid op, fallback to local once
        if llm_used:
            op = interpret_locally(question, df)
            op = validate_operation(op, df)
            source = "hybrid"
        else:
            raise

    try:
        exec_result = execute_operation(op, df)
    except HTTPException:
        if llm_used and source != "local":
            local_op = interpret_locally(question, df)
            local_op = validate_operation(local_op, df)
            exec_result = execute_operation(local_op, df)
            op = local_op
            source = "hybrid"
        else:
            raise

    chart = recommend_chart(op, exec_result)
    answer, explanation, facts, interpretations, caveats = build_explanation(question, op, exec_result, df)

    # Optionally enhance explanation with LLM
    if llm_service.is_configured():
        try:
            summary = {
                "question": question,
                "operation": op.model_dump(),
                "answer": answer,
                "facts": facts,
                "metrics": exec_result.get("metrics", {}),
                "sample_rows": exec_result.get("table", {}).get("rows", [])[:5],
            }
            llm_exp = await llm_service.generate_explanation(question, summary)
            if llm_exp:
                explanation = llm_exp
                interpretations.append("AI refined the explanation wording; computed values come from the analytics engine.")
                if source == "local":
                    source = "hybrid"
        except Exception:
            pass

    history = QueryHistory(
        dataset_id=dataset_id,
        question=question,
        interpreted_operation=op.model_dump(),
        result={
            "answer": answer,
            "explanation": explanation,
            "computed_facts": facts,
            "ai_interpretation": interpretations,
            "caveats": caveats,
            "table": exec_result.get("table", {}),
            "metrics": exec_result.get("metrics", {}),
            "chart": chart.model_dump() if chart else None,
            "source": source,
        },
        explanation=explanation,
        chart=chart.model_dump() if chart else None,
        status="completed",
    )
    db.add(history)
    db.commit()
    db.refresh(history)

    return AnalyticsResult(
        query_id=history.id,
        dataset_id=dataset_id,
        question=question,
        operation=op.model_dump(),
        answer=answer,
        explanation=explanation,
        computed_facts=facts,
        ai_interpretation=interpretations,
        caveats=caveats,
        table=exec_result.get("table", {}),
        chart=chart,
        alternative_charts=_alternative_charts(chart),
        created_at=history.created_at,
        source=source,
    )


def _alternative_charts(chart: ChartSpec | None) -> list[str]:
    if not chart:
        return []
    if chart.type in {"bar", "horizontal_bar"}:
        return ["bar", "horizontal_bar", "pie", "donut"]
    if chart.type in {"line", "area"}:
        return ["line", "area", "bar"]
    if chart.type == "donut":
        return ["donut", "pie", "bar"]
    if chart.type == "pie":
        return ["pie", "donut", "bar"]
    return []


def list_history(db: Session, limit: int = 50) -> list[QueryHistory]:
    return db.query(QueryHistory).order_by(QueryHistory.created_at.desc()).limit(limit).all()


def get_history_item(db: Session, query_id: str) -> QueryHistory:
    item = db.query(QueryHistory).filter(QueryHistory.id == query_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Query history item not found.")
    return item


def delete_history_item(db: Session, query_id: str) -> None:
    item = get_history_item(db, query_id)
    db.delete(item)
    db.commit()
