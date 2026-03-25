from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_current_user
from app import models

router = APIRouter()


@router.get("")
def get_settings(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    s = db.get(models.UserSettings, current_user.id)
    if not s:
        return {"ollama_url": "http://localhost", "ollama_port": 11434, "ollama_model": "llama3"}
    return {"ollama_url": s.ollama_url, "ollama_port": s.ollama_port, "ollama_model": s.ollama_model}


@router.put("")
def update_settings(
    body: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    s = db.get(models.UserSettings, current_user.id)
    if not s:
        s = models.UserSettings(user_id=current_user.id)
        db.add(s)
    if "ollama_url" in body:
        parsed = urlparse(body["ollama_url"])
        if parsed.scheme not in ("http", "https"):
            raise HTTPException(status_code=422, detail="ollama_url must use http or https scheme")
        s.ollama_url = body["ollama_url"]
    if "ollama_port" in body:
        try:
            port = int(body["ollama_port"])
        except (ValueError, TypeError):
            raise HTTPException(status_code=422, detail="ollama_port must be an integer")
        if not (1 <= port <= 65535):
            raise HTTPException(status_code=422, detail="ollama_port must be between 1 and 65535")
        s.ollama_port = port
    if "ollama_model" in body:
        s.ollama_model = body["ollama_model"]
    db.commit()
    return {"ollama_url": s.ollama_url, "ollama_port": s.ollama_port, "ollama_model": s.ollama_model}
