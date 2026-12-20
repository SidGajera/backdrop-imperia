from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.enquiry import Redirect

router = APIRouter(prefix="/redirects", tags=["seo"])


@router.get("/lookup")
def lookup_redirect(
    path: str = Query(..., min_length=1, max_length=512),
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, object]:
    normalized = "/" + path.strip().lstrip("/")
    if len(normalized) > 1:
        normalized = normalized.rstrip("/")
    record = db.scalar(
        select(Redirect).where(
            Redirect.from_path == normalized,
            Redirect.is_active.is_(True),
        )
    )
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No redirect found.")
    record.hit_count += 1
    db.commit()
    return {
        "from_path": record.from_path,
        "to_path": record.to_path,
        "status_code": record.status_code,
    }
