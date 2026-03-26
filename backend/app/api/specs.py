from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import Response
from urllib.parse import quote
import io
import openpyxl
from sqlalchemy.orm import Session
from pathlib import Path
from app.database import get_db
from app.dependencies import get_current_user
from app import models
from app.config import settings
from app.services.xlsx_to_md import run_markitdown
from app.services.md_cleaner import clean_md as do_clean_md
from app.services.gost_normalizer import normalize_md as do_normalize

router = APIRouter()

ALLOWED_MIMES = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
}
MAX_SIZE = 20 * 1024 * 1024  # 20 MB


@router.post("/sessions", status_code=201)
def upload_spec(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if file.content_type not in ALLOWED_MIMES:
        raise HTTPException(status_code=422, detail="Only xlsx files are accepted")

    content = file.file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(status_code=422, detail="File exceeds 20 MB limit")

    session = models.SpecSession(
        user_id=current_user.id,
        filename=file.filename,
        file_path="",
        status=models.SessionStatus.pending,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    # Sanitise filename to prevent path traversal
    safe_filename = Path(file.filename).name or "upload.xlsx"

    upload_dir = settings.upload_dir / str(session.id)
    try:
        upload_dir.mkdir(parents=True, exist_ok=True)
        file_path = upload_dir / safe_filename
        file_path.write_bytes(content)
    except OSError as e:
        session.status = models.SessionStatus.error
        session.error_message = f"Failed to save file: {e}"
        db.commit()
        raise HTTPException(status_code=500, detail="Failed to save uploaded file")

    session.file_path = str(file_path)
    session.filename = safe_filename
    db.commit()

    try:
        md_content = run_markitdown(file_path)
        if session.md_raw:
            session.md_raw.content = md_content
        else:
            db.add(models.SpecMdRaw(session_id=session.id, content=md_content))
        session.status = models.SessionStatus.stage1
        session.error_message = None
    except Exception as e:
        session.status = models.SessionStatus.error
        session.error_message = str(e)

    db.commit()
    db.refresh(session)
    return {"id": session.id, "status": session.status, "filename": session.filename}


@router.get("/sessions")
def list_sessions(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    sessions = (
        db.query(models.SpecSession)
        .filter(models.SpecSession.user_id == current_user.id)
        .all()
    )
    return [
        {"id": s.id, "filename": s.filename, "status": s.status, "created_at": s.created_at}
        for s in sessions
    ]


@router.delete("/sessions/{session_id}", status_code=200)
def delete_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    # Delete uploaded file and folder
    try:
        file_path = Path(session.file_path)
        file_path.unlink(missing_ok=True)
        upload_dir = file_path.parent
        if upload_dir.exists() and not any(upload_dir.iterdir()):
            upload_dir.rmdir()
    except OSError:
        pass
    db.query(models.SpecRow).filter(models.SpecRow.session_id == session_id).delete()
    if session.md_clean:
        db.delete(session.md_clean)
    if session.md_raw:
        db.delete(session.md_raw)
    db.delete(session)
    db.commit()
    return {"status": "deleted"}


@router.get("/sessions/{session_id}/md/raw")
def get_raw_md(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    if not session.md_raw:
        raise HTTPException(status_code=404, detail="Raw MD not found")
    return {"content": session.md_raw.content}


@router.post("/sessions/{session_id}/stage/2", status_code=200)
def run_stage2(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    if not session.md_raw:
        raise HTTPException(status_code=400, detail="Run Stage 1 first")
    cleaned = None
    try:
        cleaned = do_clean_md(session.md_raw.content)
        if cleaned:
            if session.md_clean:
                session.md_clean.content = cleaned
            else:
                db.add(models.SpecMdClean(session_id=session.id, content=cleaned))
            session.status = models.SessionStatus.stage2
        # else: no spec table found — status stays at stage1; user can edit MD manually
        session.error_message = None
    except Exception as e:
        session.status = models.SessionStatus.error
        session.error_message = str(e)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "status": session.status, "has_clean_md": bool(cleaned)}


@router.put("/sessions/{session_id}/md/clean")
def save_clean_md(
    session_id: int,
    body: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """User manually edited the cleaned MD. Save and advance to stage2."""
    session = _get_session(session_id, current_user, db)
    if not session.md_raw:
        raise HTTPException(status_code=400, detail="Run Stage 1 first")
    content = body.get("content", "").strip()
    if not content:
        raise HTTPException(status_code=422, detail="Content cannot be empty")
    if session.md_clean:
        session.md_clean.content = content
    else:
        db.add(models.SpecMdClean(session_id=session.id, content=content))
    session.status = models.SessionStatus.stage2
    db.commit()
    return {"status": session.status}


@router.get("/sessions/{session_id}/md/clean")
def get_clean_md(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    if not session.md_clean:
        raise HTTPException(status_code=404, detail="Clean MD not found")
    return {"content": session.md_clean.content}


@router.post("/sessions/{session_id}/stage/3", status_code=200)
def run_stage3(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    if not session.md_clean or not session.md_clean.content:
        raise HTTPException(status_code=400, detail="Run Stage 2 first")
    row_data_list: list = []
    try:
        row_data_list = do_normalize(session.md_clean.content)
        db.query(models.SpecRow).filter(models.SpecRow.session_id == session.id).delete()
        for rd in row_data_list:
            db.add(models.SpecRow(
                session_id=session.id,
                pos=rd.pos,
                name=rd.name,
                type_mark=rd.type_mark,
                article=rd.article,
                manufacturer=rd.manufacturer,
                unit=rd.unit,
                qty=rd.qty,
                section=rd.section,
            ))
        if row_data_list:
            session.status = models.SessionStatus.stage3
            session.error_message = None
        else:
            # Stay at stage2; user should review/edit cleaned MD
            session.error_message = "No valid rows found after normalization"
    except Exception as e:
        session.status = models.SessionStatus.error
        session.error_message = str(e)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "status": session.status, "row_count": len(row_data_list)}


@router.get("/sessions/{session_id}/rows")
def get_rows(
    session_id: int,
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    page_size = 100
    offset = (page - 1) * page_size
    rows = (
        db.query(models.SpecRow)
        .filter(models.SpecRow.session_id == session.id)
        .order_by(models.SpecRow.pos)
        .offset(offset)
        .limit(page_size)
        .all()
    )
    total = db.query(models.SpecRow).filter(models.SpecRow.session_id == session.id).count()
    return {
        "rows": [
            {
                "id": r.id, "pos": r.pos, "name": r.name,
                "type_mark": r.type_mark, "article": r.article,
                "manufacturer": r.manufacturer, "unit": r.unit,
                "qty": r.qty, "section": r.section,
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/sessions/{session_id}/rows/{row_id}", status_code=200)
def patch_row(
    session_id: int,
    row_id: int,
    body: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _get_session(session_id, current_user, db)
    row = db.get(models.SpecRow, row_id)
    if not row or row.session_id != session_id:
        raise HTTPException(status_code=404, detail="Row not found")
    ALLOWED = {"name", "type_mark", "article", "manufacturer", "unit", "qty"}
    for field, value in body.items():
        if field in ALLOWED:
            setattr(row, field, value)
    db.commit()
    return {"status": "ok"}


@router.delete("/sessions/{session_id}/rows/{row_id}", status_code=200)
def delete_row(
    session_id: int,
    row_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _get_session(session_id, current_user, db)
    # Check existence BEFORE entering savepoint
    row = db.get(models.SpecRow, row_id)
    if not row or row.session_id != session_id:
        raise HTTPException(status_code=404, detail="Row not found")
    with db.begin_nested():
        rows = (
            db.query(models.SpecRow)
            .filter(models.SpecRow.session_id == session_id)
            .with_for_update()
            .order_by(models.SpecRow.pos)
            .all()
        )
        db.delete(row)
        remaining = [r for r in rows if r.id != row_id]
        for i, r in enumerate(remaining, 1):
            r.pos = i
    db.commit()
    return {"status": "ok"}


@router.post("/sessions/{session_id}/rerun", status_code=200)
def rerun_stage(
    session_id: int,
    body: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    stage = body.get("stage")
    if stage not in (1, 2):
        raise HTTPException(status_code=422, detail="stage must be 1 or 2")
    session = _get_session(session_id, current_user, db)
    # Validate preconditions BEFORE mutating
    if stage == 2 and not session.md_raw:
        raise HTTPException(status_code=400, detail="Run Stage 1 first")
    # Clear downstream data
    db.query(models.SpecRow).filter(models.SpecRow.session_id == session_id).delete()
    if stage == 1:
        if session.md_raw:
            db.delete(session.md_raw)
        if session.md_clean:
            db.delete(session.md_clean)
        db.flush()
        db.refresh(session)
        try:
            md_content = run_markitdown(Path(session.file_path))
            db.add(models.SpecMdRaw(session_id=session.id, content=md_content))
            session.status = models.SessionStatus.stage1
            session.error_message = None
        except Exception as e:
            session.status = models.SessionStatus.error
            session.error_message = str(e)
    else:  # stage == 2
        if session.md_clean:
            db.delete(session.md_clean)
        db.flush()
        db.refresh(session)
        try:
            cleaned = do_clean_md(session.md_raw.content)
            if cleaned:
                db.add(models.SpecMdClean(session_id=session.id, content=cleaned))
                session.status = models.SessionStatus.stage2
            session.error_message = None
        except Exception as e:
            session.status = models.SessionStatus.error
            session.error_message = str(e)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "status": session.status}


@router.post("/sessions/{session_id}/finish", status_code=200)
def finish_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    if session.status != models.SessionStatus.stage3:
        raise HTTPException(status_code=400, detail="Stage 3 must be completed first")
    session.status = models.SessionStatus.done
    db.commit()
    return {"id": session.id, "status": session.status}


@router.get("/sessions/{session_id}/download/md")
def download_md(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    content = None
    if session.md_clean:
        content = session.md_clean.content
    elif session.md_raw:
        content = session.md_raw.content
    if not content:
        raise HTTPException(status_code=404, detail="No MD content available")
    base = (session.filename or f"session_{session_id}").rsplit(".", 1)[0]
    filename = base + ".md"
    encoded = quote(filename, safe="")
    return Response(
        content=content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
    )


@router.get("/sessions/{session_id}/download/xlsx")
def download_xlsx(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    rows = (
        db.query(models.SpecRow)
        .filter(models.SpecRow.session_id == session.id)
        .order_by(models.SpecRow.pos)
        .all()
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No normalized rows available")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Спецификация"
    headers = ["№", "Наименование", "Тип/марка", "Артикул", "Производитель", "Ед.", "Кол.", "Раздел"]
    ws.append(headers)
    for r in rows:
        ws.append([r.pos, r.name, r.type_mark, r.article, r.manufacturer, r.unit, r.qty, r.section])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    base = (session.filename or f"session_{session_id}").rsplit(".", 1)[0]
    filename = base + "_spec.xlsx"
    encoded = quote(filename, safe="")
    return Response(
        content=buf.read(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
    )


@router.get("/sessions/{session_id}")
def get_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _get_session(session_id, current_user, db)
    return {
        "id": session.id,
        "filename": session.filename,
        "status": session.status,
        "error_message": session.error_message,
        "created_at": session.created_at,
    }


def _get_session(
    session_id: int,
    current_user: models.User,
    db: Session,
) -> models.SpecSession:
    session = db.get(models.SpecSession, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session
