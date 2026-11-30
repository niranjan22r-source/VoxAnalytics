from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services import dataset_service

router = APIRouter(prefix="/datasets", tags=["datasets"])


def _dataset_out(ds):
    return {
        "id": ds.id,
        "name": ds.name,
        "original_filename": ds.original_filename,
        "file_type": ds.file_type,
        "file_size": ds.file_size,
        "row_count": ds.row_count,
        "column_count": ds.column_count,
        "columns": ds.columns or [],
        "created_at": ds.created_at,
        "updated_at": ds.updated_at,
    }


@router.post("/upload")
async def upload_dataset(file: UploadFile = File(...), db: Session = Depends(get_db)):
    ds = await dataset_service.upload_dataset(db, file)
    return {"dataset": _dataset_out(ds), "profile": ds.profile}


@router.get("")
def list_datasets(db: Session = Depends(get_db)):
    datasets = dataset_service.list_datasets(db)
    return {"datasets": [_dataset_out(ds) for ds in datasets]}


@router.get("/{dataset_id}")
def get_dataset(dataset_id: str, db: Session = Depends(get_db)):
    ds = dataset_service.get_dataset_or_404(db, dataset_id)
    return {"dataset": {**_dataset_out(ds), "profile": ds.profile}}


@router.get("/{dataset_id}/profile")
def get_dataset_profile(dataset_id: str, db: Session = Depends(get_db)):
    ds = dataset_service.get_dataset_or_404(db, dataset_id)
    return {"dataset_id": ds.id, "profile": ds.profile}


@router.get("/{dataset_id}/preview")
def get_dataset_preview(dataset_id: str, limit: int = 20, db: Session = Depends(get_db)):
    ds = dataset_service.get_dataset_or_404(db, dataset_id)
    return dataset_service.get_preview(ds, limit=limit)


@router.delete("/{dataset_id}")
def delete_dataset(dataset_id: str, db: Session = Depends(get_db)):
    dataset_service.delete_dataset(db, dataset_id)
    return {"status": "deleted", "dataset_id": dataset_id}
