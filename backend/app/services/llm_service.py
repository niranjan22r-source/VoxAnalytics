import json
import logging
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class LLMNotConfiguredError(Exception):
    pass


def is_configured() -> bool:
    return bool(settings.ai_api_key and settings.ai_api_key.strip())


async def interpret_query(question: str, schema: dict[str, Any]) -> dict[str, Any]:
    if not is_configured():
        raise LLMNotConfiguredError("AI API key is not configured.")

    system = (
        "You are a data analytics planner. Convert the user's question into a JSON object for a safe analytics engine. "
        "Return ONLY valid JSON. No markdown, no explanation. "
        "Allowed operations: describe,count,sum,mean,median,min,max,group_by,sort,filter,top_n,value_counts,correlation,missing_values,duplicates,time_series,histogram. "
        "Schema: {operation, column, columns, group_by, agg, filters:[{column,operator,value}], sort_by, sort_order, limit, time_column, interval, bins, chart_type}. "
        "Use only columns that exist in the provided dataset schema. "
        "Choose the simplest operation that answers the question. "
        "For totals/averages/min/max of a metric, use sum/mean/min/max with column. "
        "For 'which X has highest Y', use group_by with group_by=X, column=Y, agg=sum (or count if counting), sort_order=desc, limit=1 unless user asks for more. "
        "For trends over time, use time_series with time_column, column, agg=sum (or count), interval=month unless specified. "
        "For distribution, use histogram or value_counts. "
        "For missing values, use missing_values. For duplicates, use duplicates. "
        "If the question cannot be mapped safely, return {\"operation\":\"describe\"}."
    )

    user = json.dumps({
        "question": question,
        "dataset_schema": schema,
    }, ensure_ascii=False)

    base = settings.ai_base_url.rstrip("/")
    url = f"{base}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.ai_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.ai_model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except Exception as e:
        logger.warning("LLM request failed: %s", type(e).__name__)
        raise

    try:
        content = data["choices"][0]["message"]["content"]
    except Exception as e:
        raise ValueError(f"Unexpected LLM response format: {e}")

    return _parse_json_object(content)


async def generate_explanation(question: str, result_summary: dict[str, Any]) -> str | None:
    if not is_configured():
        return None
    system = (
        "You are a helpful data analyst. Explain the computed analytics result in clear, simple language for a non-technical user. "
        "Use only the facts provided. Do not invent numbers. Keep it concise (2-5 sentences)."
    )
    user = json.dumps({"question": question, "computed_result": result_summary}, ensure_ascii=False)
    base = settings.ai_base_url.rstrip("/")
    url = f"{base}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.ai_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.ai_model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def _parse_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    # Strip markdown fences
    if text.startswith("```"):
        text = text.strip("`")
        lines = text.splitlines()
        if lines and lines[0].lower().startswith("json"):
            lines = lines[1:]
        text = "\n".join(lines).strip()
    # Find first JSON object
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM did not return a JSON object.")
    obj = json.loads(text[start : end + 1])
    if not isinstance(obj, dict):
        raise ValueError("LLM JSON is not an object.")
    return obj
