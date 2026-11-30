from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.models import Dataset
from app.schemas.analytics import AnalyticsQueryRequest
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.post("/query")
async def query(req: AnalyticsQueryRequest, db: Session = Depends(get_db)):
    result = await analytics_service.run_query(db, req.dataset_id, req.question)
    return result.model_dump(mode="json")


@router.get("/history")
def history(limit: int = 50, db: Session = Depends(get_db)):
    items = analytics_service.list_history(db, limit=limit)
    ds_map = {}
    out = []
    for item in items:
        if item.dataset_id not in ds_map:
            ds = db.query(Dataset).filter(Dataset.id == item.dataset_id).first()
            ds_map[item.dataset_id] = ds.name if ds else None
        result = item.result or {}
        out.append({
            "id": item.id,
            "dataset_id": item.dataset_id,
            "dataset_name": ds_map[item.dataset_id],
            "question": item.question,
            "answer": result.get("answer", ""),
            "status": item.status,
            "chart_type": (item.chart or {}).get("type") if item.chart else None,
            "created_at": item.created_at,
        })
    return {"history": out}


@router.get("/history/{query_id}")
def history_item(query_id: str, db: Session = Depends(get_db)):
    item = analytics_service.get_history_item(db, query_id)
    ds = db.query(Dataset).filter(Dataset.id == item.dataset_id).first()
    return {
        "id": item.id,
        "dataset_id": item.dataset_id,
        "dataset_name": ds.name if ds else None,
        "question": item.question,
        "interpreted_operation": item.interpreted_operation,
        "result": item.result,
        "explanation": item.explanation,
        "chart": item.chart,
        "status": item.status,
        "error": item.error,
        "created_at": item.created_at,
    }


@router.delete("/history/{query_id}")
def delete_history(query_id: str, db: Session = Depends(get_db)):
    analytics_service.delete_history_item(db, query_id)
    return {"status": "deleted", "query_id": query_id}
