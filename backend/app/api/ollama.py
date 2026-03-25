import re
import json
import httpx
from urllib.parse import urlparse, urlunparse
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_current_user
from app import models

router = APIRouter()


def _get_ollama_base(user: models.User, db: Session) -> str:
    user_settings = db.get(models.UserSettings, user.id)
    if not user_settings:
        return "http://localhost:11434"
    parsed = urlparse(user_settings.ollama_url)
    netloc = f"{parsed.hostname}:{user_settings.ollama_port}"
    return urlunparse((parsed.scheme, netloc, "", "", "", ""))


@router.get("/health")
def ollama_health(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    base = _get_ollama_base(current_user, db)
    user_settings = db.get(models.UserSettings, current_user.id)
    model = user_settings.ollama_model if user_settings else "llama3"
    try:
        resp = httpx.get(f"{base}/api/tags", timeout=5)
        available_models = [m["name"] for m in resp.json().get("models", [])]
        model_loaded = any(model in m for m in available_models)
        return {
            "status": "ok",
            "model_loaded": model_loaded,
            "model": model,
            "available": available_models,
        }
    except Exception as e:
        return {"status": "unreachable", "error": str(e), "model_loaded": False}


EXTRACT_PROMPT = (
    "Extract the article number, manufacturer, and type/marking from the following equipment name.\n"
    'Respond ONLY with valid JSON in this exact format: {{"article": "...", "manufacturer": "...", "type_mark": "..."}}\n'
    "Use null for fields that cannot be determined.\n"
    "Equipment name: {name}"
)


@router.post("/extract")
def ollama_extract(
    body: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    name = body.get("name", "")
    if not name:
        raise HTTPException(status_code=422, detail="name is required")
    base = _get_ollama_base(current_user, db)
    user_settings = db.get(models.UserSettings, current_user.id)
    model = user_settings.ollama_model if user_settings else "llama3"
    try:
        resp = httpx.post(
            f"{base}/api/generate",
            json={
                "model": model,
                "prompt": EXTRACT_PROMPT.format(name=name),
                "stream": False,
            },
            timeout=30,
        )
        raw_text = resp.json().get("response", "")
        match = re.search(r"\{.*?\}", raw_text, re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group())
                return {
                    "parsed": True,
                    "article": parsed.get("article"),
                    "manufacturer": parsed.get("manufacturer"),
                    "type_mark": parsed.get("type_mark"),
                }
            except json.JSONDecodeError:
                pass
        return {"parsed": False, "raw_text": raw_text}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Ollama unreachable: {e}")
