from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.report import DatasetSummaryExportRequest, ReportExportRequest
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/export")
def export_report(req: ReportExportRequest, db: Session = Depends(get_db)):
    fmt = req.format.lower()
    if req.query_id:
        if fmt == "csv":
            name, data = report_service.export_query_csv(db, req.query_id)
            return Response(
                content=data,
                media_type="text/csv",
                headers={"Content-Disposition": f'attachment; filename="{name}"'},
            )
        if fmt == "pdf":
            name, data = report_service.export_query_pdf(db, req.query_id, title=req.title, chart_image=req.chart_image)
            return Response(
                content=data,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{name}"'},
            )
    if req.dataset_id and fmt == "csv":
        name, data = report_service.export_dataset_summary_csv(db, req.dataset_id)
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )
    return Response(content=b"Unsupported export request", status_code=400, media_type="text/plain")
