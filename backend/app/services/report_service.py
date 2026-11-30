import base64
import csv
import io
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.models import Dataset, QueryHistory
from app.services import dataset_service


def _get_history(db: Session, query_id: str) -> QueryHistory:
    item = db.query(QueryHistory).filter(QueryHistory.id == query_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Query history item not found.")
    return item


def export_query_csv(db: Session, query_id: str) -> tuple[str, bytes]:
    item = _get_history(db, query_id)
    result = item.result or {}
    table = result.get("table", {})
    columns = table.get("columns", [])
    rows = table.get("rows", [])
    if not columns:
        # fallback to metrics
        columns = ["metric", "value"]
        rows = [{"metric": k, "value": v} for k, v in (result.get("metrics") or {}).items()]

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow({c: _csv_cell(r.get(c)) for c in columns})
    name = f"query-{query_id}.csv"
    return name, buf.getvalue().encode("utf-8")


def _csv_cell(v):
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        return str(v)
    return v


def export_dataset_summary_csv(db: Session, dataset_id: str) -> tuple[str, bytes]:
    ds = dataset_service.get_dataset_or_404(db, dataset_id)
    profile = ds.profile or {}
    cols = profile.get("columns", [])
    buf = io.StringIO()
    fieldnames = ["name", "dtype", "inferred_type", "non_null", "missing", "unique"]
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for c in cols:
        writer.writerow(c)
    name = f"{ds.name.replace(' ', '_')}_summary.csv"
    return name, buf.getvalue().encode("utf-8")


def export_query_pdf(db: Session, query_id: str, title: str | None = None, chart_image: str | None = None) -> tuple[str, bytes]:
    try:
        from fpdf import FPDF
        from fpdf.enums import XPos, YPos
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF export dependency missing: {e}")

    item = _get_history(db, query_id)
    ds = db.query(Dataset).filter(Dataset.id == item.dataset_id).first()
    result = item.result or {}
    table = result.get("table", {})
    columns = table.get("columns", [])
    rows = table.get("rows", [])

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "VoxAnalytics Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 8, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(0, 0, 0)

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 13)
    pdf.multi_cell(0, 8, _safe_pdf_text(title or "Analytics Result"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 11)
    if ds:
        pdf.multi_cell(0, 7, _safe_pdf_text(f"Dataset: {ds.name} ({ds.original_filename})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.multi_cell(0, 7, _safe_pdf_text(f"Question: {item.question}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)

    answer = result.get("answer") or item.explanation or ""
    if answer:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Key Result", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 7, _safe_pdf_text(answer), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    facts = result.get("computed_facts", [])
    if facts:
        pdf.ln(1)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Computed Facts", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 11)
        for f in facts[:10]:
            pdf.multi_cell(0, 6, f"- {_safe_pdf_text(str(f))}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    explanation = result.get("explanation") or ""
    if explanation and explanation != answer:
        pdf.ln(1)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Explanation", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 7, _safe_pdf_text(explanation), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if chart_image:
        try:
            img_bytes, img_type = _decode_data_url(chart_image)
            with io.BytesIO(img_bytes) as img_buf:
                pdf.ln(2)
                pdf.set_font("Helvetica", "B", 12)
                pdf.cell(0, 8, "Visualization", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                img_buf.seek(0)
                pdf.image(img_buf, w=170)
        except Exception:
            pass

    if columns and rows:
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Data Table", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", size=9)
        max_cols = min(len(columns), 6)
        display_cols = columns[:max_cols]
        col_w = max(25, min(45, 180 // max_cols))
        pdf.set_fill_color(240, 240, 240)
        for c in display_cols:
            pdf.cell(col_w, 7, _safe_pdf_text(str(c))[:20], border=1, fill=True, new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.ln()
        for r in rows[:25]:
            for c in display_cols:
                pdf.cell(col_w, 7, _safe_pdf_text(str(r.get(c, "")))[:20], border=1, new_x=XPos.RIGHT, new_y=YPos.TOP)
            pdf.ln()
        if len(columns) > max_cols:
            pdf.set_font("Helvetica", "I", 8)
            pdf.cell(0, 6, f"Showing first {max_cols} of {len(columns)} columns.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    out = bytes(pdf.output())
    name = f"report-{query_id}.pdf"
    return name, out


def _safe_pdf_text(text: str) -> str:
    # fpdf core fonts are latin-1 limited; replace unsupported chars
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _decode_data_url(data_url: str) -> tuple[bytes, str]:
    if not data_url.startswith("data:"):
        raise ValueError("Invalid data URL")
    header, b64 = data_url.split(",", 1)
    if "png" in header:
        img_type = "PNG"
    elif "jpeg" in header or "jpg" in header:
        img_type = "JPEG"
    else:
        img_type = "PNG"
    return base64.b64decode(b64), img_type
