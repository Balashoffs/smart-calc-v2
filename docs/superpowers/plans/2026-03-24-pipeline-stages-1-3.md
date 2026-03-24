# Specification Pipeline (Stages 1–3) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a full-stack web app that accepts an xlsx specification file, converts it to Markdown, cleans it, normalizes it to GOST 21.110-2013 format, and lets users review and edit results at each step.

**Architecture:** FastAPI async backend with PostgreSQL (SQLAlchemy + Alembic), Vue 3 + TypeScript + Pinia frontend. Pipeline runs in three sequential stages within a wizard UI; each stage result is stored in the DB and editable before proceeding.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy 2.x, Alembic, python-jose, passlib[bcrypt], markitdown, httpx, python-multipart, Vue 3, TypeScript, Pinia, Vue Router 4, Axios, Vite, PostgreSQL 15+

---

## File Map

### Backend (`backend/`)

| File | Responsibility |
|---|---|
| `pyproject.toml` | Dependencies and project metadata |
| `alembic.ini` + `alembic/versions/001_initial.py` | DB migration |
| `app/main.py` | FastAPI app, CORS, router registration |
| `app/config.py` | Settings via pydantic-settings (DB URL, JWT secret, upload dir) |
| `app/database.py` | SQLAlchemy engine, `SessionLocal`, `Base`, `get_db` |
| `app/models.py` | ORM: `User`, `UserSettings`, `SpecSession`, `SpecMdRaw`, `SpecMdClean`, `SpecRow` |
| `app/schemas.py` | Pydantic request/response schemas for all endpoints |
| `app/dependencies.py` | `get_current_user` (JWT decode + DB lookup) |
| `app/api/auth.py` | `POST /api/auth/login`, `/refresh`, `/logout` |
| `app/api/specs.py` | Upload, run stage, rerun, PATCH/DELETE rows, download, session CRUD |
| `app/api/ollama.py` | `GET /api/ollama/health`, `POST /api/ollama/extract` |
| `app/api/settings.py` | `GET /api/settings`, `PUT /api/settings` |
| `app/services/xlsx_to_md.py` | `run_markitdown(file_path: Path) -> str` |
| `app/services/md_cleaner.py` | `clean_md(raw_md: str) -> str \| None` |
| `app/services/gost_normalizer.py` | `normalize_md(clean_md: str) -> list[RowData]` |
| `tests/conftest.py` | pytest fixtures: test DB, test client, auth headers |
| `tests/test_auth.py` | Login, refresh, logout, protected route |
| `tests/test_specs.py` | Upload, run stage, rerun, PATCH/DELETE rows |
| `tests/test_md_cleaner.py` | MD cleaning logic unit tests |
| `tests/test_gost_normalizer.py` | Column mapping, section detection, qty coercion |

### Frontend (`frontend/`)

| File | Responsibility |
|---|---|
| `src/main.ts` | App bootstrap, Pinia, Router |
| `src/router/index.ts` | Routes: `/login`, `/sessions`, `/sessions/:id`, `/settings` |
| `src/api/client.ts` | Axios instance + auto-refresh interceptor |
| `src/api/auth.ts` | `login()`, `logout()`, `refresh()` |
| `src/api/sessions.ts` | `upload()`, `runStage()`, `rerun()`, `patchRow()`, `deleteRow()`, `download()` |
| `src/api/ollama.ts` | `checkHealth()`, `extract()` |
| `src/api/settings.ts` | `getSettings()`, `updateSettings()` |
| `src/stores/auth.ts` | Auth state, login/logout actions |
| `src/stores/sessions.ts` | Session list and detail state |
| `src/stores/settings.ts` | Ollama settings + health cache (30s TTL) |
| `src/views/LoginView.vue` | Login form |
| `src/views/SessionsView.vue` | Session list + upload button |
| `src/views/SessionDetailView.vue` | Wizard container (Steps 1–3) |
| `src/views/SettingsView.vue` | Ollama settings form |
| `src/components/WizardSteps.vue` | Step indicator (1/2/3) with status icons |
| `src/components/MdViewer.vue` | Read-only Markdown display (pre-formatted) |
| `src/components/MdEditor.vue` | Textarea for editing cleaned MD |
| `src/components/SpecRowsTable.vue` | Paginated editable table (100 rows/page) |
| `src/components/LlmExtractModal.vue` | LLM suggestion popup: edit + apply |
| `src/components/OllamaStatus.vue` | Health status badge |
| `src/components/ConfirmDialog.vue` | Reusable confirmation dialog |

---

## Task 1: Backend Scaffolding

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/main.py`

- [ ] **Step 1: Create `backend/pyproject.toml`**

```toml
[project]
name = "smart-calc-v2"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.111",
    "uvicorn[standard]>=0.30",
    "sqlalchemy>=2.0",
    "alembic>=1.13",
    "psycopg2-binary>=2.9",
    "python-jose[cryptography]>=3.3",
    "passlib[bcrypt]>=1.7",
    "python-multipart>=0.0.9",
    "httpx>=0.27",
    "markitdown>=0.0.1",
    "pydantic-settings>=2.0",
]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-asyncio>=0.23", "httpx>=0.27"]
```

- [ ] **Step 2: Create `backend/app/config.py`**

```python
from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    database_url: str = "postgresql://postgres:postgres@localhost:5432/smart_calc"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    upload_dir: Path = Path("uploads")

    class Config:
        env_file = ".env"

settings = Settings()
settings.upload_dir.mkdir(exist_ok=True)
```

- [ ] **Step 3: Create `backend/app/main.py`**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import auth, specs, ollama, settings as settings_router

app = FastAPI(title="SmartCalc v2")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(specs.router, prefix="/api/specs", tags=["specs"])
app.include_router(ollama.router, prefix="/api/ollama", tags=["ollama"])
app.include_router(settings_router.router, prefix="/api/settings", tags=["settings"])
```

- [ ] **Step 4: Verify app starts**

```bash
cd backend
pip install -e ".[dev]"
uvicorn app.main:app --reload
```
Expected: server starts on port 8000, `GET /docs` returns 200.

- [ ] **Step 5: Commit**

```bash
git add backend/
git commit -m "feat: backend scaffolding — FastAPI app, config, CORS"
```

---

## Task 2: Database Models and Migration

**Files:**
- Create: `backend/app/database.py`
- Create: `backend/app/models.py`
- Create: `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/001_initial.py`

- [ ] **Step 1: Create `backend/app/database.py`**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from app.config import settings

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 2: Create `backend/app/models.py`**

```python
import enum
from datetime import datetime
from sqlalchemy import (
    Integer, String, Text, DateTime, ForeignKey, Enum as SAEnum,
    Boolean, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class SessionStatus(str, enum.Enum):
    pending = "pending"
    stage1 = "stage1"
    stage2 = "stage2"
    stage3 = "stage3"
    done = "done"
    error = "error"

class SpecSection(str, enum.Enum):
    equipment = "equipment"
    products = "products"
    materials = "materials"

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    sessions: Mapped[list["SpecSession"]] = relationship(back_populates="user")
    settings: Mapped["UserSettings"] = relationship(back_populates="user", uselist=False)

class UserSettings(Base):
    __tablename__ = "user_settings"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    ollama_url: Mapped[str] = mapped_column(String(255), default="http://localhost")
    ollama_port: Mapped[int] = mapped_column(Integer, default=11434)
    ollama_model: Mapped[str] = mapped_column(String(100), default="llama3")
    user: Mapped["User"] = relationship(back_populates="settings")

class SpecSession(Base):
    __tablename__ = "spec_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[SessionStatus] = mapped_column(SAEnum(SessionStatus), default=SessionStatus.pending)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    user: Mapped["User"] = relationship(back_populates="sessions")
    md_raw: Mapped["SpecMdRaw"] = relationship(back_populates="session", uselist=False)
    md_clean: Mapped["SpecMdClean"] = relationship(back_populates="session", uselist=False)
    rows: Mapped[list["SpecRow"]] = relationship(back_populates="session", order_by="SpecRow.pos")

class SpecMdRaw(Base):
    __tablename__ = "spec_md_raw"
    session_id: Mapped[int] = mapped_column(ForeignKey("spec_sessions.id"), primary_key=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    session: Mapped["SpecSession"] = relationship(back_populates="md_raw")

class SpecMdClean(Base):
    __tablename__ = "spec_md_clean"
    session_id: Mapped[int] = mapped_column(ForeignKey("spec_sessions.id"), primary_key=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    session: Mapped["SpecSession"] = relationship(back_populates="md_clean")

class SpecRow(Base):
    __tablename__ = "spec_rows"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("spec_sessions.id"), nullable=False)
    pos: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    type_mark: Mapped[str | None] = mapped_column(Text, nullable=True)
    article: Mapped[str | None] = mapped_column(Text, nullable=True)
    manufacturer: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    section: Mapped[SpecSection] = mapped_column(SAEnum(SpecSection), default=SpecSection.equipment)
    session: Mapped["SpecSession"] = relationship(back_populates="rows")
```

- [ ] **Step 3: Initialize Alembic and create migration**

```bash
cd backend
alembic init alembic
# Edit alembic/env.py: add "from app.models import Base" and set target_metadata = Base.metadata
# Edit alembic.ini: set sqlalchemy.url = postgresql://postgres:postgres@localhost:5432/smart_calc
alembic revision --autogenerate -m "initial"
alembic upgrade head
```
Expected: tables created in PostgreSQL.

- [ ] **Step 4: Commit**

```bash
git add backend/app/database.py backend/app/models.py backend/alembic/
git commit -m "feat: database models and initial Alembic migration"
```

---

## Task 3: Auth Endpoints

**Files:**
- Create: `backend/app/schemas.py` (auth schemas)
- Create: `backend/app/dependencies.py`
- Create: `backend/app/api/auth.py`
- Create: `backend/tests/conftest.py`, `backend/tests/test_auth.py`

- [ ] **Step 1: Write failing tests**

`backend/tests/conftest.py`:
```python
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.database import Base, get_db
from app import models
from passlib.context import CryptContext

TEST_DB = "postgresql://postgres:postgres@localhost:5432/smart_calc_test"
engine = create_engine(TEST_DB)
TestingSessionLocal = sessionmaker(bind=engine)
pwd_context = CryptContext(schemes=["bcrypt"])

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)

@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()

@pytest.fixture
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()

@pytest.fixture
def test_user(db):
    user = models.User(email="test@test.com", hashed_password=pwd_context.hash("password"))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@pytest.fixture
def auth_headers(client, test_user):
    resp = client.post("/api/auth/login", json={"email": "test@test.com", "password": "password"})
    token = resp.cookies.get("access_token") or resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
```

`backend/tests/test_auth.py`:
```python
def test_login_success(client, test_user):
    resp = client.post("/api/auth/login", json={"email": "test@test.com", "password": "password"})
    assert resp.status_code == 200
    assert "access_token" in resp.json()

def test_login_wrong_password(client, test_user):
    resp = client.post("/api/auth/login", json={"email": "test@test.com", "password": "wrong"})
    assert resp.status_code == 401

def test_protected_route_without_token(client):
    resp = client.get("/api/specs/sessions")
    assert resp.status_code == 401

def test_protected_route_with_token(client, auth_headers):
    resp = client.get("/api/specs/sessions", headers=auth_headers)
    assert resp.status_code == 200
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd backend && pytest tests/test_auth.py -v
```
Expected: ImportError or 404 — endpoints don't exist yet.

- [ ] **Step 3: Implement auth schemas and dependencies**

`backend/app/schemas.py` (auth section):
```python
from pydantic import BaseModel, EmailStr

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
```

`backend/app/dependencies.py`:
```python
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app import models

bearer = HTTPBearer()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
) -> models.User:
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        user_id: int = payload.get("sub")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user
```

`backend/app/api/auth.py`:
```python
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from jose import jwt
from passlib.context import CryptContext
from app.database import get_db
from app.config import settings
from app.schemas import LoginRequest, TokenResponse
from app import models

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"])

def create_token(user_id: int, expire_minutes: int) -> str:
    expire = datetime.utcnow() + timedelta(minutes=expire_minutes)
    return jwt.encode({"sub": user_id, "exp": expire}, settings.jwt_secret, algorithm=settings.jwt_algorithm)

@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == req.email).first()
    if not user or not pwd_context.verify(req.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    access_token = create_token(user.id, settings.access_token_expire_minutes)
    return TokenResponse(access_token=access_token)
```

- [ ] **Step 4: Add stub sessions endpoint so auth test passes**

In `backend/app/api/specs.py` (minimal stub):
```python
from fastapi import APIRouter, Depends
from app.dependencies import get_current_user

router = APIRouter()

@router.get("/sessions")
def list_sessions(current_user=Depends(get_current_user)):
    return []
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
cd backend && pytest tests/test_auth.py -v
```
Expected: all 4 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/auth.py backend/app/dependencies.py backend/app/schemas.py backend/tests/
git commit -m "feat: JWT auth endpoints and test fixtures"
```

---

## Task 4: File Upload + Stage 1 (xlsx → MD)

**Files:**
- Create: `backend/app/services/xlsx_to_md.py`
- Modify: `backend/app/api/specs.py`
- Create: `backend/tests/test_specs.py`

- [ ] **Step 1: Write failing test for Stage 1**

`backend/tests/test_specs.py`:
```python
import io
from pathlib import Path

SAMPLE_XLSX = Path("input_data/text/xlsx/ЭОМ 1.xlsx")  # adjust path as needed

def test_upload_creates_session(client, auth_headers):
    with open(SAMPLE_XLSX, "rb") as f:
        resp = client.post(
            "/api/specs/sessions",
            files={"file": ("ЭОМ 1.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=auth_headers,
        )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "stage1"
    assert data["id"] is not None

def test_upload_rejects_oversized_file(client, auth_headers):
    big_file = io.BytesIO(b"x" * (21 * 1024 * 1024))  # 21 MB
    resp = client.post(
        "/api/specs/sessions",
        files={"file": ("big.xlsx", big_file, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=auth_headers,
    )
    assert resp.status_code == 422

def test_upload_rejects_wrong_mime(client, auth_headers):
    resp = client.post(
        "/api/specs/sessions",
        files={"file": ("bad.txt", b"hello", "text/plain")},
        headers=auth_headers,
    )
    assert resp.status_code == 422

def test_get_session_raw_md(client, auth_headers):
    with open(SAMPLE_XLSX, "rb") as f:
        resp = client.post(
            "/api/specs/sessions",
            files={"file": ("ЭОМ 1.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=auth_headers,
        )
    session_id = resp.json()["id"]
    resp = client.get(f"/api/specs/sessions/{session_id}/md/raw", headers=auth_headers)
    assert resp.status_code == 200
    assert "## " in resp.json()["content"]  # markitdown produces markdown headers
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd backend && pytest tests/test_specs.py -v
```
Expected: FAIL — endpoints don't exist.

- [ ] **Step 3: Create `backend/app/services/xlsx_to_md.py`**

```python
from pathlib import Path
from markitdown import MarkItDown

def run_markitdown(file_path: Path) -> str:
    """Convert xlsx file to Markdown using markitdown."""
    md = MarkItDown()
    result = md.convert(str(file_path))
    return result.text_content
```

- [ ] **Step 4: Implement upload endpoint in `backend/app/api/specs.py`**

```python
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from pathlib import Path
from app.database import get_db
from app.dependencies import get_current_user
from app import models
from app.config import settings
from app.services.xlsx_to_md import run_markitdown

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

    # Create session record first to get ID for directory naming
    session = models.SpecSession(
        user_id=current_user.id,
        filename=file.filename,
        file_path="",  # set after save
        status=models.SessionStatus.pending,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    # Save file
    upload_dir = settings.upload_dir / str(session.id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = upload_dir / file.filename
    file_path.write_bytes(content)

    session.file_path = str(file_path)
    db.commit()

    # Run Stage 1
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
def list_sessions(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    sessions = db.query(models.SpecSession).filter(models.SpecSession.user_id == current_user.id).all()
    return [{"id": s.id, "filename": s.filename, "status": s.status, "created_at": s.created_at} for s in sessions]

@router.get("/sessions/{session_id}/md/raw")
def get_raw_md(session_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = _get_session(session_id, current_user, db)
    if not session.md_raw:
        raise HTTPException(status_code=404, detail="Raw MD not found")
    return {"content": session.md_raw.content}

def _get_session(session_id: int, current_user: models.User, db: Session) -> models.SpecSession:
    session = db.get(models.SpecSession, session_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session
```

- [ ] **Step 5: Run tests**

```bash
cd backend && pytest tests/test_specs.py::test_upload_creates_session tests/test_specs.py::test_upload_rejects_oversized_file tests/test_specs.py::test_upload_rejects_wrong_mime tests/test_specs.py::test_get_session_raw_md -v
```
Expected: all 4 PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/xlsx_to_md.py backend/app/api/specs.py backend/tests/test_specs.py
git commit -m "feat: file upload endpoint and Stage 1 xlsx→MD conversion"
```

---

## Task 5: Stage 2 — MD Cleaning Service

**Files:**
- Create: `backend/app/services/md_cleaner.py`
- Create: `backend/tests/test_md_cleaner.py`
- Modify: `backend/app/api/specs.py` (add run stage 2 endpoint)

- [ ] **Step 1: Write failing unit tests**

`backend/tests/test_md_cleaner.py`:
```python
from app.services.md_cleaner import clean_md

STAMP_TABLE = """## О проекте
| Объект | Unnamed: 1 | Название чертежа | Шифр |
| --- | --- | --- | --- |
| Стадион "Газпром Арена" | NaN | Спецификация оборудования | 15/137/12 |
"""

SPEC_TABLE = """## Спецификация
| Поз. | Наименование | Тип, марка | Код продукции | Поставщик | Ед. измерения | Кол. |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2 | 3 | 4 | 5 | 6 | 7.0 |
| NaN | NaN | NaN | NaN | NaN | NaN | NaN |
| KL | Реле миниатюрное | IR-230AC-4CO-D | IR-230AC-4CO-D | DKC | шт. | 21.0 |
| NaN | Колодка 3-х уровневая | IR-B4-SC-2 | IR-B4-SC-2 | DKC | шт. | 21.0 |
"""

SECTION_ROW_TABLE = """## Лист1
| 1 | Unnamed: 1 | Оборудование щитов УСО | NaN | NaN | NaN | NaN |
| --- | --- | --- | --- | --- | --- | --- |
| KL | NaN | Реле миниатюрное | IR-230AC | DKC | шт. | 5 |
"""

def test_removes_stamp_table():
    result = clean_md(STAMP_TABLE + SPEC_TABLE)
    assert "Газпром Арена" not in result
    assert "Реле миниатюрное" in result

def test_removes_nan_only_rows():
    result = clean_md(SPEC_TABLE)
    # Row with all NaN should be gone
    assert "| NaN | NaN | NaN | NaN | NaN | NaN | NaN |" not in result

def test_removes_numeric_header_row():
    result = clean_md(SPEC_TABLE)
    assert "| 1 | 2 | 3 | 4 | 5 | 6 | 7.0 |" not in result

def test_keeps_valid_rows():
    result = clean_md(SPEC_TABLE)
    assert "Реле миниатюрное" in result
    assert "Колодка 3-х уровневая" in result

def test_keeps_section_markers():
    result = clean_md(SECTION_ROW_TABLE)
    assert "Оборудование щитов УСО" in result

def test_returns_none_when_no_spec_table():
    result = clean_md(STAMP_TABLE)  # only stamp, no spec
    assert result is None

def test_simple_6col_spec_no_header():
    md = """## Лист1
| Автоматический выключатель трёхплюсный, 32А | Unnamed: 1 | 2CDS253001R0324 | ABB | шт. | 1 |
| --- | --- | --- | --- | --- | --- |
| Автоматический выключатель однополюсный, 6А | NaN | 2CDS251001R0064 | ABB | шт. | 17 |
"""
    result = clean_md(md)
    assert result is not None
    assert "Автоматический выключатель" in result
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd backend && pytest tests/test_md_cleaner.py -v
```
Expected: ImportError — module doesn't exist yet.

- [ ] **Step 3: Implement `backend/app/services/md_cleaner.py`**

```python
import re
from typing import Optional

UNITS = {"шт.", "шт", "м.", "м", "м²", "м³", "кг", "т", "упак.", "упак", "компл.", "компл", "л", "пм", "п.м."}
STAMP_KEYWORDS = {"объект", "шифр", "название чертежа", "стадия", "примечание", "лист"}
SPEC_KEYWORDS = {"наименование", "ед", "кол", "количество"}

def _parse_md_tables(md: str) -> list[dict]:
    """Extract tables from MD text. Returns list of {header, rows, heading}."""
    tables = []
    current_heading = ""
    lines = md.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("## ") or line.startswith("# "):
            current_heading = line.lstrip("#").strip()
        elif line.startswith("|") and i + 1 < len(lines) and re.match(r"\|\s*-+", lines[i + 1]):
            header_row = [c.strip() for c in line.strip("|").split("|")]
            separator_idx = i + 1
            data_rows = []
            j = separator_idx + 1
            while j < len(lines) and lines[j].startswith("|"):
                cells = [c.strip() for c in lines[j].strip("|").split("|")]
                data_rows.append(cells)
                j += 1
            tables.append({"heading": current_heading, "header": header_row, "rows": data_rows, "start": i, "end": j})
            i = j
            continue
        i += 1
    return tables

def _is_stamp_table(table: dict) -> bool:
    header_text = " ".join(table["header"]).lower()
    return any(kw in header_text for kw in STAMP_KEYWORDS)

def _is_spec_table(table: dict) -> bool:
    header_text = " ".join(table["header"]).lower()
    if any(kw in header_text for kw in SPEC_KEYWORDS):
        return True
    # Detect by data: any row with a recognized unit
    for row in table["rows"]:
        if any(cell in UNITS for cell in row):
            return True
    return False

def _cell_is_empty(cell: str) -> bool:
    return cell in ("", "NaN", "nan", "None")

def _row_is_all_empty_except_one(row: list[str]) -> bool:
    """Row where almost all cells are NaN/empty (stamp label or document ref rows)."""
    non_empty = [c for c in row if not _cell_is_empty(c)]
    return len(non_empty) <= 1

def _row_is_numeric_header(row: list[str]) -> bool:
    """Row like ['1','2','3','4','5'] — technical markitdown artifact."""
    non_empty = [c for c in row if not _cell_is_empty(c)]
    return len(non_empty) >= 3 and all(re.match(r"^\d+(\.\d+)?$", c) for c in non_empty)

def _row_has_unit_and_qty(row: list[str]) -> bool:
    has_unit = any(c in UNITS for c in row)
    has_qty = any(re.match(r"^\d+(\.\d+)?$", c) for c in row if not _cell_is_empty(c))
    return has_unit and has_qty

def _row_is_section_marker(row: list[str]) -> bool:
    """Row with section name but no unit/qty."""
    non_empty = [c for c in row if not _cell_is_empty(c)]
    return 1 <= len(non_empty) <= 3 and not _row_has_unit_and_qty(row)

def _build_clean_md(table: dict) -> str:
    lines = []
    if table["heading"]:
        lines.append(f"## {table['heading']}")
    header = table["header"]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join(["---"] * len(header)) + " |")
    for row in table["rows"]:
        if _row_is_all_empty_except_one(row):
            continue
        if _row_is_numeric_header(row):
            continue
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)

def clean_md(raw_md: str) -> Optional[str]:
    """
    Parse raw markitdown output, discard stamp tables, filter junk rows.
    Returns cleaned MD string, or None if no specification table found.
    """
    tables = _parse_md_tables(raw_md)
    spec_tables = [t for t in tables if not _is_stamp_table(t) and _is_spec_table(t)]
    if not spec_tables:
        return None
    return "\n\n".join(_build_clean_md(t) for t in spec_tables)
```

- [ ] **Step 4: Run unit tests**

```bash
cd backend && pytest tests/test_md_cleaner.py -v
```
Expected: all tests PASS.

- [ ] **Step 5: Add Stage 2 endpoint to `backend/app/api/specs.py`**

```python
from app.services.md_cleaner import clean_md as do_clean_md

@router.post("/sessions/{session_id}/stage/2", status_code=200)
def run_stage2(session_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = _get_session(session_id, current_user, db)
    if not session.md_raw:
        raise HTTPException(status_code=400, detail="Run Stage 1 first")
    try:
        cleaned = do_clean_md(session.md_raw.content)
        clean_content = cleaned or ""  # None means no table found; store empty, status stays stage1
        if session.md_clean:
            session.md_clean.content = clean_content
        else:
            db.add(models.SpecMdClean(session_id=session.id, content=clean_content))
        if cleaned:
            session.status = models.SessionStatus.stage2
        # else: stay at stage1, frontend shows warning + textarea
        session.error_message = None
    except Exception as e:
        session.status = models.SessionStatus.error
        session.error_message = str(e)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "status": session.status, "has_clean_md": bool(cleaned)}

@router.put("/sessions/{session_id}/md/clean")
def save_clean_md(session_id: int, body: dict, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """User manually edited the cleaned MD. Save and advance to stage2."""
    session = _get_session(session_id, current_user, db)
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
def get_clean_md(session_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = _get_session(session_id, current_user, db)
    if not session.md_clean:
        raise HTTPException(status_code=404, detail="Clean MD not found")
    return {"content": session.md_clean.content}
```

- [ ] **Step 6: Add integration tests for Stage 2**

In `tests/test_specs.py`:
```python
def test_run_stage2(client, auth_headers):
    # Upload first
    with open(SAMPLE_XLSX, "rb") as f:
        resp = client.post("/api/specs/sessions", files={"file": ("ЭОМ 1.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=auth_headers)
    session_id = resp.json()["id"]
    # Run stage 2
    resp = client.post(f"/api/specs/sessions/{session_id}/stage/2", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["status"] in ("stage2", "stage1")  # stage1 if no valid table found
```

- [ ] **Step 7: Run all tests**

```bash
cd backend && pytest tests/ -v
```
Expected: all tests PASS.

- [ ] **Step 8: Commit**

```bash
git add backend/app/services/md_cleaner.py backend/app/api/specs.py backend/tests/test_md_cleaner.py backend/tests/test_specs.py
git commit -m "feat: Stage 2 MD cleaning service and endpoint"
```

---

## Task 6: Stage 3 — GOST Normalization Service

**Files:**
- Create: `backend/app/services/gost_normalizer.py`
- Create: `backend/tests/test_gost_normalizer.py`
- Modify: `backend/app/api/specs.py` (add Stage 3 endpoint)

- [ ] **Step 1: Write failing unit tests**

`backend/tests/test_gost_normalizer.py`:
```python
from app.services.gost_normalizer import normalize_md, RowData

MD_WITH_HEADER = """## Лист1
| Наименование и техническая характеристика | Тип, марка | Код продукции | Поставщик | Ед. измерения | Кол. |
| --- | --- | --- | --- | --- | --- |
| Реле миниатюрное | IR-230AC-4CO-D | IR-230AC-4CO-D | DKC | шт. | 21.0 |
| Колодка 3-х уровневая | IR-B4-SC-2 | IR-B4-SC-2 | DKC | шт. | 5.0 |
"""

MD_NO_HEADER = """## Лист1
| Автоматический выключатель трёхплюсный, 32А | Unnamed: 1 | 2CDS253001R0324 | ABB | шт. | 1 |
| --- | --- | --- | --- | --- | --- |
| Автоматический выключатель однополюсный, 6А | NaN | 2CDS251001R0064 | ABB | шт. | 17 |
"""

MD_WITH_SECTIONS = """## Спецификация
| Поз. | Наименование | Тип, марка | Код | Поставщик | Ед. изм. | Кол. |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Оборудование | NaN | NaN | NaN | NaN | NaN |
| KL | Реле миниатюрное | IR-230AC | IR-230AC | DKC | шт. | 21.0 |
| 5 | Кабельная продукция | NaN | NaN | NaN | NaN | NaN |
| NaN | Кабель контрольный | КППГЭнг | NaN | Россия | м | 300.0 |
"""

def test_normalize_with_header_returns_rows():
    rows = normalize_md(MD_WITH_HEADER)
    assert len(rows) == 2
    assert rows[0].name == "Реле миниатюрное"
    assert rows[0].type_mark == "IR-230AC-4CO-D"
    assert rows[0].qty == 21
    assert rows[0].pos == 1
    assert rows[1].pos == 2

def test_normalize_no_header_positional_mapping():
    rows = normalize_md(MD_NO_HEADER)
    assert len(rows) == 2
    assert rows[0].name == "Автоматический выключатель трёхплюсный, 32А"
    assert rows[0].article == "2CDS253001R0324"
    assert rows[0].manufacturer == "ABB"
    assert rows[0].unit == "шт."
    assert rows[0].qty == 1

def test_qty_coercion_from_float_string():
    rows = normalize_md(MD_WITH_HEADER)
    assert isinstance(rows[0].qty, int)
    assert rows[0].qty == 21

def test_section_detection():
    rows = normalize_md(MD_WITH_SECTIONS)
    assert rows[0].section == "equipment"
    assert rows[1].section == "materials"  # after "Кабельная продукция" marker

def test_pos_is_auto_sequential():
    rows = normalize_md(MD_WITH_HEADER)
    assert [r.pos for r in rows] == [1, 2]
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd backend && pytest tests/test_gost_normalizer.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement `backend/app/services/gost_normalizer.py`**

```python
import re
from dataclasses import dataclass
from typing import Optional
from app.services.md_cleaner import _parse_md_tables, _cell_is_empty, UNITS, _row_has_unit_and_qty, _row_is_section_marker

SECTION_KEYWORDS = {
    "equipment": ["оборудован", "щит", "шкаф", "установк", "прибор", "изделия"],
    "materials": ["материал", "кабел", "провод", "труб", "лоток", "короб", "арматур"],
    "products": ["изделия", "крепеж", "метиз"],
}

HEADER_MAP = {
    "name": ["наименование"],
    "type_mark": ["тип", "марка", "обозначение"],
    "article": ["код", "артикул", "каталог"],
    "manufacturer": ["производитель", "поставщик", "завод"],
    "unit": ["ед", "единица"],
    "qty": ["кол", "количество"],
}

@dataclass
class RowData:
    pos: int
    name: str
    type_mark: Optional[str]
    article: Optional[str]
    manufacturer: Optional[str]
    unit: str
    qty: int
    section: str

def _detect_section(text: str) -> Optional[str]:
    text_lower = text.lower()
    for section, keywords in SECTION_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return section
    return None

def _map_columns_by_header(header: list[str]) -> dict[str, int]:
    mapping = {}
    for i, col in enumerate(header):
        col_lower = col.lower()
        if _cell_is_empty(col) or col.startswith("Unnamed"):
            continue
        for field, keywords in HEADER_MAP.items():
            if any(kw in col_lower for kw in keywords) and field not in mapping:
                mapping[field] = i
    return mapping

def _map_columns_positional(n_cols: int) -> dict[str, int]:
    """Fallback: name, type_mark, article, manufacturer, unit, qty by position."""
    order = ["name", "type_mark", "article", "manufacturer", "unit", "qty"]
    return {field: i for i, field in enumerate(order) if i < n_cols}

def _coerce_qty(val: str) -> int:
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return 0

def _clean_cell(val: str) -> Optional[str]:
    if _cell_is_empty(val):
        return None
    return val.strip()

def normalize_md(clean_md: str) -> list[RowData]:
    tables = _parse_md_tables(clean_md)
    rows: list[RowData] = []
    pos_counter = 0
    current_section = "equipment"

    for table in tables:
        header = table["header"]
        # Try keyword mapping first
        col_map = _map_columns_by_header(header)
        # If we couldn't map name+unit+qty, fall back to positional
        if not all(k in col_map for k in ["name", "unit", "qty"]):
            col_map = _map_columns_positional(len(header))

        for row in table["rows"]:
            # Section marker: update current section, skip as data row
            if _row_is_section_marker(row):
                marker_text = " ".join(c for c in row if not _cell_is_empty(c))
                detected = _detect_section(marker_text)
                if detected:
                    current_section = detected
                continue

            # Skip rows without unit+qty
            if not _row_has_unit_and_qty(row):
                continue

            name_idx = col_map.get("name", 0)
            unit_idx = col_map.get("unit", -1)
            qty_idx = col_map.get("qty", -1)

            name = _clean_cell(row[name_idx]) if name_idx < len(row) else None
            if not name:
                continue

            unit_val = row[unit_idx] if unit_idx >= 0 and unit_idx < len(row) else ""
            qty_val = row[qty_idx] if qty_idx >= 0 and qty_idx < len(row) else "0"

            # Find unit from row if index mapping failed
            if not unit_val or _cell_is_empty(unit_val):
                unit_val = next((c for c in row if c in UNITS), "шт.")

            pos_counter += 1
            rows.append(RowData(
                pos=pos_counter,
                name=name,
                type_mark=_clean_cell(row[col_map["type_mark"]]) if "type_mark" in col_map and col_map["type_mark"] < len(row) else None,
                article=_clean_cell(row[col_map["article"]]) if "article" in col_map and col_map["article"] < len(row) else None,
                manufacturer=_clean_cell(row[col_map["manufacturer"]]) if "manufacturer" in col_map and col_map["manufacturer"] < len(row) else None,
                unit=unit_val,
                qty=_coerce_qty(qty_val),
                section=current_section,
            ))

    return rows
```

- [ ] **Step 4: Run tests**

```bash
cd backend && pytest tests/test_gost_normalizer.py -v
```
Expected: all tests PASS.

- [ ] **Step 5: Add Stage 3 endpoint to `backend/app/api/specs.py`**

```python
from app.services.gost_normalizer import normalize_md as do_normalize

@router.post("/sessions/{session_id}/stage/3", status_code=200)
def run_stage3(session_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = _get_session(session_id, current_user, db)
    if not session.md_clean or not session.md_clean.content:
        raise HTTPException(status_code=400, detail="Run Stage 2 first")
    row_data_list = []
    try:
        row_data_list = do_normalize(session.md_clean.content)
        # Delete existing rows
        db.query(models.SpecRow).filter(models.SpecRow.session_id == session.id).delete()
        # Insert new rows
        for rd in row_data_list:
            db.add(models.SpecRow(
                session_id=session.id, pos=rd.pos, name=rd.name,
                type_mark=rd.type_mark, article=rd.article,
                manufacturer=rd.manufacturer, unit=rd.unit,
                qty=rd.qty, section=rd.section,
            ))
        session.status = models.SessionStatus.stage3
        session.error_message = None
        if not row_data_list:
            session.error_message = "No valid rows found after normalization"
    except Exception as e:
        session.status = models.SessionStatus.error
        session.error_message = str(e)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "status": session.status, "row_count": len(row_data_list)}

@router.get("/sessions/{session_id}/rows")
def get_rows(session_id: int, page: int = 1, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = _get_session(session_id, current_user, db)
    PAGE_SIZE = 100
    offset = (page - 1) * PAGE_SIZE
    rows = db.query(models.SpecRow).filter(models.SpecRow.session_id == session_id).order_by(models.SpecRow.pos).offset(offset).limit(PAGE_SIZE).all()
    total = db.query(models.SpecRow).filter(models.SpecRow.session_id == session_id).count()
    return {
        "rows": [{"id": r.id, "pos": r.pos, "name": r.name, "type_mark": r.type_mark,
                  "article": r.article, "manufacturer": r.manufacturer, "unit": r.unit,
                  "qty": r.qty, "section": r.section} for r in rows],
        "total": total,
        "page": page,
        "page_size": PAGE_SIZE,
    }
```

- [ ] **Step 6: Run all tests**

```bash
cd backend && pytest tests/ -v
```
Expected: all tests PASS.

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/gost_normalizer.py backend/app/api/specs.py backend/tests/test_gost_normalizer.py
git commit -m "feat: Stage 3 GOST normalization service and endpoint"
```

---

## Task 7: Row Edit, Delete, Re-run, Finish, Download Endpoints

**Files:**
- Modify: `backend/app/api/specs.py`
- Modify: `backend/tests/test_specs.py`

- [ ] **Step 1: Write failing tests**

In `tests/test_specs.py`:
```python
def _run_full_pipeline(client, auth_headers, xlsx_path=SAMPLE_XLSX):
    with open(xlsx_path, "rb") as f:
        session_id = client.post("/api/specs/sessions", files={"file": ("f.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=auth_headers).json()["id"]
    client.post(f"/api/specs/sessions/{session_id}/stage/2", headers=auth_headers)
    client.post(f"/api/specs/sessions/{session_id}/stage/3", headers=auth_headers)
    return session_id

def test_patch_row(client, auth_headers):
    session_id = _run_full_pipeline(client, auth_headers)
    rows = client.get(f"/api/specs/sessions/{session_id}/rows", headers=auth_headers).json()["rows"]
    row_id = rows[0]["id"]
    resp = client.patch(f"/api/specs/sessions/{session_id}/rows/{row_id}", json={"article": "NEWARTICLE"}, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["article"] == "NEWARTICLE"

def test_delete_row_renumbers(client, auth_headers):
    session_id = _run_full_pipeline(client, auth_headers)
    rows = client.get(f"/api/specs/sessions/{session_id}/rows", headers=auth_headers).json()["rows"]
    assert len(rows) >= 2
    row_id = rows[0]["id"]
    client.delete(f"/api/specs/sessions/{session_id}/rows/{row_id}", headers=auth_headers)
    rows_after = client.get(f"/api/specs/sessions/{session_id}/rows", headers=auth_headers).json()["rows"]
    assert rows_after[0]["pos"] == 1  # re-numbered

def test_rerun_stage1_clears_downstream(client, auth_headers):
    session_id = _run_full_pipeline(client, auth_headers)
    with open(SAMPLE_XLSX, "rb") as f:
        resp = client.post(f"/api/specs/sessions/{session_id}/rerun", json={"stage": 1}, headers=auth_headers)
    assert resp.status_code == 200
    # Rows should be cleared
    rows = client.get(f"/api/specs/sessions/{session_id}/rows", headers=auth_headers).json()["rows"]
    assert rows == []

def test_download_md(client, auth_headers):
    session_id = _run_full_pipeline(client, auth_headers)
    resp = client.get(f"/api/specs/sessions/{session_id}/download/md", headers=auth_headers)
    assert resp.status_code == 200
    assert "text/plain" in resp.headers["content-type"] or "text/markdown" in resp.headers["content-type"]
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd backend && pytest tests/test_specs.py::test_patch_row tests/test_specs.py::test_delete_row_renumbers tests/test_specs.py::test_rerun_stage1_clears_downstream tests/test_specs.py::test_download_md -v
```
Expected: FAIL — 404 or 405.

- [ ] **Step 3: Implement remaining endpoints in `backend/app/api/specs.py`**

```python
from fastapi import Response
from sqlalchemy import select, update

@router.patch("/sessions/{session_id}/rows/{row_id}")
def patch_row(session_id: int, row_id: int, body: dict, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    _get_session(session_id, current_user, db)
    row = db.get(models.SpecRow, row_id)
    if not row or row.session_id != session_id:
        raise HTTPException(status_code=404, detail="Row not found")
    allowed = {"name", "type_mark", "article", "manufacturer", "unit", "qty", "section"}
    for field, value in body.items():
        if field in allowed:
            setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "pos": row.pos, "name": row.name, "type_mark": row.type_mark,
            "article": row.article, "manufacturer": row.manufacturer, "unit": row.unit,
            "qty": row.qty, "section": row.section}

@router.delete("/sessions/{session_id}/rows/{row_id}", status_code=204)
def delete_row(session_id: int, row_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    _get_session(session_id, current_user, db)
    row = db.get(models.SpecRow, row_id)
    if not row or row.session_id != session_id:
        raise HTTPException(status_code=404, detail="Row not found")
    # Lock all rows of this session and re-number transactionally
    with db.begin_nested():
        db.delete(row)
        db.flush()
        remaining = db.query(models.SpecRow).filter(
            models.SpecRow.session_id == session_id
        ).with_for_update().order_by(models.SpecRow.pos).all()
        for i, r in enumerate(remaining, start=1):
            r.pos = i
    db.commit()

@router.post("/sessions/{session_id}/rerun")
def rerun_stage(session_id: int, body: dict, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    stage = body.get("stage")
    if stage not in (1, 2):
        raise HTTPException(status_code=422, detail="stage must be 1 or 2")
    session = _get_session(session_id, current_user, db)
    # Delete downstream data
    db.query(models.SpecRow).filter(models.SpecRow.session_id == session_id).delete()
    if stage <= 2:
        db.query(models.SpecMdClean).filter(models.SpecMdClean.session_id == session_id).delete()
    if stage == 1:
        db.query(models.SpecMdRaw).filter(models.SpecMdRaw.session_id == session_id).delete()
        session.status = models.SessionStatus.pending
    else:
        session.status = models.SessionStatus.stage1
    session.error_message = None
    db.commit()
    # Re-run the requested stage
    if stage == 1:
        try:
            md_content = run_markitdown(Path(session.file_path))
            db.add(models.SpecMdRaw(session_id=session.id, content=md_content))
            session.status = models.SessionStatus.stage1
        except Exception as e:
            session.status = models.SessionStatus.error
            session.error_message = str(e)
        db.commit()
    else:
        # Stage 2 re-run — raw MD already exists
        if session.md_raw:
            cleaned = do_clean_md(session.md_raw.content)
            db.add(models.SpecMdClean(session_id=session.id, content=cleaned or ""))
            session.status = models.SessionStatus.stage2 if cleaned else models.SessionStatus.stage1
            db.commit()
    db.refresh(session)
    return {"id": session.id, "status": session.status}

@router.post("/sessions/{session_id}/finish")
def finish_session(session_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = _get_session(session_id, current_user, db)
    session.status = models.SessionStatus.done
    db.commit()
    return {"status": session.status}

@router.get("/sessions/{session_id}/download/md")
def download_clean_md(session_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = _get_session(session_id, current_user, db)
    content = session.md_clean.content if session.md_clean else (session.md_raw.content if session.md_raw else "")
    return Response(content=content, media_type="text/markdown",
                    headers={"Content-Disposition": f'attachment; filename="{session.filename}.md"'})
```

- [ ] **Step 4: Run all tests**

```bash
cd backend && pytest tests/ -v
```
Expected: all tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/specs.py backend/tests/test_specs.py
git commit -m "feat: row edit/delete, rerun, finish, and download endpoints"
```

---

## Task 8: Ollama and Settings Endpoints

**Files:**
- Create: `backend/app/api/ollama.py`
- Create: `backend/app/api/settings.py`
- Modify: `backend/app/schemas.py`

- [ ] **Step 1: Implement `backend/app/api/ollama.py`**

```python
from fastapi import APIRouter, Depends, HTTPException
import httpx
import json
from app.dependencies import get_current_user
from app.database import get_db
from app import models
from sqlalchemy.orm import Session

router = APIRouter()

def _get_ollama_base(user: models.User, db: Session) -> str:
    settings = db.get(models.UserSettings, user.id)
    if not settings:
        return "http://localhost:11434"
    return f"{settings.ollama_url}:{settings.ollama_port}"

@router.get("/health")
def ollama_health(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    base = _get_ollama_base(current_user, db)
    user_settings = db.get(models.UserSettings, current_user.id)
    model = user_settings.ollama_model if user_settings else "llama3"
    try:
        resp = httpx.get(f"{base}/api/tags", timeout=5)
        available_models = [m["name"] for m in resp.json().get("models", [])]
        model_loaded = any(model in m for m in available_models)
        return {"status": "ok", "model_loaded": model_loaded, "model": model, "available": available_models}
    except Exception as e:
        return {"status": "unreachable", "error": str(e), "model_loaded": False}

EXTRACT_PROMPT = """Extract the article number, manufacturer, and type/marking from the following equipment name.
Respond ONLY with valid JSON in this exact format: {{"article": "...", "manufacturer": "...", "type_mark": "..."}}
Use null for fields that cannot be determined.
Equipment name: {name}"""

@router.post("/extract")
def ollama_extract(body: dict, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    name = body.get("name", "")
    if not name:
        raise HTTPException(status_code=422, detail="name is required")
    base = _get_ollama_base(current_user, db)
    user_settings = db.get(models.UserSettings, current_user.id)
    model = user_settings.ollama_model if user_settings else "llama3"
    try:
        resp = httpx.post(f"{base}/api/generate", json={
            "model": model,
            "prompt": EXTRACT_PROMPT.format(name=name),
            "stream": False,
        }, timeout=30)
        raw_text = resp.json().get("response", "")
        # Try to parse JSON from response
        try:
            # Extract JSON object from potentially noisy response
            match = __import__("re").search(r'\{.*?\}', raw_text, __import__("re").DOTALL)
            if match:
                parsed = json.loads(match.group())
                return {"parsed": True, "article": parsed.get("article"), "manufacturer": parsed.get("manufacturer"), "type_mark": parsed.get("type_mark")}
        except json.JSONDecodeError:
            pass
        return {"parsed": False, "raw_text": raw_text}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Ollama unreachable: {e}")
```

- [ ] **Step 2: Implement `backend/app/api/settings.py`**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_current_user
from app import models

router = APIRouter()

@router.get("")
def get_settings(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    s = db.get(models.UserSettings, current_user.id)
    if not s:
        return {"ollama_url": "http://localhost", "ollama_port": 11434, "ollama_model": "llama3"}
    return {"ollama_url": s.ollama_url, "ollama_port": s.ollama_port, "ollama_model": s.ollama_model}

@router.put("")
def update_settings(body: dict, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    s = db.get(models.UserSettings, current_user.id)
    if not s:
        s = models.UserSettings(user_id=current_user.id)
        db.add(s)
    if "ollama_url" in body:
        s.ollama_url = body["ollama_url"]
    if "ollama_port" in body:
        s.ollama_port = int(body["ollama_port"])
    if "ollama_model" in body:
        s.ollama_model = body["ollama_model"]
    db.commit()
    return {"ollama_url": s.ollama_url, "ollama_port": s.ollama_port, "ollama_model": s.ollama_model}
```

- [ ] **Step 3: Run all backend tests**

```bash
cd backend && pytest tests/ -v
```
Expected: all tests PASS.

- [ ] **Step 4: Commit**

```bash
git add backend/app/api/ollama.py backend/app/api/settings.py
git commit -m "feat: Ollama health/extract and user settings endpoints"
```

---

## Task 9: Frontend Scaffolding + Auth

**Files:**
- Create: `frontend/` (Vite + Vue 3 project)
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/stores/auth.ts`
- Create: `frontend/src/views/LoginView.vue`
- Create: `frontend/src/router/index.ts`

- [ ] **Step 1: Scaffold Vue 3 project**

```bash
cd smart_calc_v2
npm create vite@latest frontend -- --template vue-ts
cd frontend
npm install
npm install pinia axios vue-router@4
```

- [ ] **Step 2: Create `frontend/src/api/client.ts`**

```typescript
import axios from 'axios'

const client = axios.create({
  baseURL: 'http://localhost:8000/api',
  withCredentials: true,
})

// Store token in memory
let accessToken: string | null = null

export function setToken(token: string) { accessToken = token }
export function clearToken() { accessToken = null }

client.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  return config
})

client.interceptors.response.use(
  (res) => res,
  async (error) => {
    if (error.response?.status === 401) {
      clearToken()
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default client
```

- [ ] **Step 3: Create `frontend/src/api/auth.ts`**

```typescript
import client, { setToken, clearToken } from './client'

export async function login(email: string, password: string) {
  const resp = await client.post('/auth/login', { email, password })
  setToken(resp.data.access_token)
  return resp.data
}

export async function logout() {
  clearToken()
}
```

- [ ] **Step 4: Create `frontend/src/stores/auth.ts`**

```typescript
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { login as apiLogin, logout as apiLogout } from '@/api/auth'

export const useAuthStore = defineStore('auth', () => {
  const isAuthenticated = ref(false)

  async function login(email: string, password: string) {
    await apiLogin(email, password)
    isAuthenticated.value = true
  }

  async function logout() {
    await apiLogout()
    isAuthenticated.value = false
  }

  return { isAuthenticated, login, logout }
})
```

- [ ] **Step 5: Create `frontend/src/router/index.ts`**

```typescript
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: () => import('@/views/LoginView.vue'), meta: { public: true } },
    { path: '/sessions', component: () => import('@/views/SessionsView.vue') },
    { path: '/sessions/:id', component: () => import('@/views/SessionDetailView.vue') },
    { path: '/settings', component: () => import('@/views/SettingsView.vue') },
    { path: '/', redirect: '/sessions' },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.isAuthenticated) return '/login'
})

export default router
```

- [ ] **Step 6: Create `frontend/src/views/LoginView.vue`**

```vue
<template>
  <div class="login-container">
    <form @submit.prevent="handleLogin">
      <h1>SmartCalc v2</h1>
      <input v-model="email" type="email" placeholder="Email" required />
      <input v-model="password" type="password" placeholder="Password" required />
      <button type="submit" :disabled="loading">Login</button>
      <p v-if="error" class="error">{{ error }}</p>
    </form>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const email = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')
const router = useRouter()
const auth = useAuthStore()

async function handleLogin() {
  loading.value = true
  error.value = ''
  try {
    await auth.login(email.value, password.value)
    router.push('/sessions')
  } catch {
    error.value = 'Invalid credentials'
  } finally {
    loading.value = false
  }
}
</script>
```

- [ ] **Step 7: Wire up `frontend/src/main.ts`**

```typescript
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'

createApp(App).use(createPinia()).use(router).mount('#app')
```

- [ ] **Step 8: Verify login works end-to-end**

Start backend: `cd backend && uvicorn app.main:app --reload`
Start frontend: `cd frontend && npm run dev`
Open `http://localhost:5173/login`, log in with a test user (create one in DB first).

```bash
# Create test user in psql
cd backend
python -c "
from app.database import SessionLocal
from app import models
from passlib.context import CryptContext
db = SessionLocal()
pwd = CryptContext(schemes=['bcrypt']).hash('password')
user = models.User(email='admin@test.com', hashed_password=pwd)
db.add(user)
db.commit()
print('User created')
"
```

Expected: login redirects to `/sessions`.

- [ ] **Step 9: Commit**

```bash
git add frontend/
git commit -m "feat: Vue 3 frontend scaffold, router, auth store, login view"
```

---

## Task 10: Sessions List + Upload

**Files:**
- Create: `frontend/src/api/sessions.ts`
- Create: `frontend/src/stores/sessions.ts`
- Create: `frontend/src/views/SessionsView.vue`

- [ ] **Step 1: Create `frontend/src/api/sessions.ts`**

```typescript
import client from './client'

export async function getSessions() {
  return (await client.get('/specs/sessions')).data
}

export async function uploadSpec(file: File) {
  const form = new FormData()
  form.append('file', file)
  return (await client.post('/specs/sessions', form)).data
}

export async function getSession(id: number) {
  return (await client.get(`/specs/sessions/${id}`)).data
}

export async function runStage(sessionId: number, stage: number) {
  return (await client.post(`/specs/sessions/${sessionId}/stage/${stage}`)).data
}

export async function rerun(sessionId: number, stage: number) {
  return (await client.post(`/specs/sessions/${sessionId}/rerun`, { stage })).data
}

export async function saveCleanMd(sessionId: number, content: string) {
  return (await client.put(`/specs/sessions/${sessionId}/md/clean`, { content })).data
}

export async function getRows(sessionId: number, page = 1) {
  return (await client.get(`/specs/sessions/${sessionId}/rows`, { params: { page } })).data
}

export async function patchRow(sessionId: number, rowId: number, data: object) {
  return (await client.patch(`/specs/sessions/${sessionId}/rows/${rowId}`, data)).data
}

export async function deleteRow(sessionId: number, rowId: number) {
  await client.delete(`/specs/sessions/${sessionId}/rows/${rowId}`)
}

export async function finishSession(sessionId: number) {
  return (await client.post(`/specs/sessions/${sessionId}/finish`)).data
}

export async function downloadMd(sessionId: number) {
  return client.get(`/specs/sessions/${sessionId}/download/md`, { responseType: 'blob' })
}
```

- [ ] **Step 2: Create `frontend/src/views/SessionsView.vue`**

```vue
<template>
  <div>
    <h1>Спецификации</h1>
    <input type="file" accept=".xlsx,.xls" @change="handleUpload" />
    <p v-if="uploading">Загрузка...</p>
    <p v-if="uploadError" class="error">{{ uploadError }}</p>
    <table v-if="sessions.length">
      <thead><tr><th>#</th><th>Файл</th><th>Статус</th><th>Дата</th><th></th></tr></thead>
      <tbody>
        <tr v-for="s in sessions" :key="s.id">
          <td>{{ s.id }}</td>
          <td>{{ s.filename }}</td>
          <td>{{ s.status }}</td>
          <td>{{ new Date(s.created_at).toLocaleDateString() }}</td>
          <td><router-link :to="`/sessions/${s.id}`">Открыть</router-link></td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="!uploading">Нет загруженных спецификаций.</p>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getSessions, uploadSpec } from '@/api/sessions'

const sessions = ref<any[]>([])
const uploading = ref(false)
const uploadError = ref('')
const router = useRouter()

onMounted(async () => { sessions.value = await getSessions() })

async function handleUpload(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  uploading.value = true
  uploadError.value = ''
  try {
    const session = await uploadSpec(file)
    router.push(`/sessions/${session.id}`)
  } catch (err: any) {
    uploadError.value = err.response?.data?.detail || 'Ошибка загрузки'
  } finally {
    uploading.value = false
  }
}
</script>
```

- [ ] **Step 3: Verify sessions page works**

Open `http://localhost:5173/sessions`. Upload an xlsx file. Should redirect to session detail (which we'll build next).

- [ ] **Step 4: Commit**

```bash
git add frontend/src/api/sessions.ts frontend/src/views/SessionsView.vue
git commit -m "feat: sessions list view and file upload"
```

---

## Task 11: Session Detail View — Wizard (Steps 1–3)

**Files:**
- Create: `frontend/src/components/WizardSteps.vue`
- Create: `frontend/src/components/MdViewer.vue`
- Create: `frontend/src/components/MdEditor.vue`
- Create: `frontend/src/components/ConfirmDialog.vue`
- Create: `frontend/src/views/SessionDetailView.vue`

- [ ] **Step 1: Create `frontend/src/components/WizardSteps.vue`**

```vue
<template>
  <div class="wizard-steps">
    <div v-for="(label, i) in steps" :key="i" :class="['step', stepClass(i + 1)]">
      <span class="step-num">{{ i + 1 }}</span>
      <span class="step-label">{{ label }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ currentStep: number; completedUpTo: number }>()
const steps = ['xlsx → MD', 'Очистка', 'Нормализация ГОСТ']

function stepClass(step: number) {
  if (step === props.currentStep) return 'active'
  if (step <= props.completedUpTo) return 'done'
  return 'pending'
}
</script>
```

- [ ] **Step 2: Create `frontend/src/components/MdViewer.vue`**

```vue
<template>
  <pre class="md-viewer">{{ content }}</pre>
</template>
<script setup lang="ts">
defineProps<{ content: string }>()
</script>
```

- [ ] **Step 3: Create `frontend/src/components/MdEditor.vue`**

```vue
<template>
  <div>
    <textarea v-model="local" class="md-editor" rows="20" />
    <button @click="$emit('save', local)">Сохранить</button>
  </div>
</template>
<script setup lang="ts">
import { ref, watch } from 'vue'
const props = defineProps<{ modelValue: string }>()
const emit = defineEmits<{ save: [string]; 'update:modelValue': [string] }>()
const local = ref(props.modelValue)
watch(() => props.modelValue, v => local.value = v)
</script>
```

- [ ] **Step 4: Create `frontend/src/components/ConfirmDialog.vue`**

```vue
<template>
  <div v-if="open" class="dialog-overlay">
    <div class="dialog">
      <p>{{ message }}</p>
      <button @click="$emit('confirm')">Да</button>
      <button @click="$emit('cancel')">Отмена</button>
    </div>
  </div>
</template>
<script setup lang="ts">
defineProps<{ open: boolean; message: string }>()
defineEmits(['confirm', 'cancel'])
</script>
```

- [ ] **Step 5: Create `frontend/src/views/SessionDetailView.vue`**

```vue
<template>
  <div>
    <WizardSteps :currentStep="currentStep" :completedUpTo="completedStep" />
    <ConfirmDialog
      :open="confirmOpen"
      message="Re-running this stage will delete all changes made in subsequent steps. Continue?"
      @confirm="doRerun"
      @cancel="confirmOpen = false"
    />

    <!-- Step 1 -->
    <div v-if="currentStep === 1">
      <h2>Шаг 1 — Исходный Markdown</h2>
      <MdViewer v-if="rawMd" :content="rawMd" />
      <button @click="downloadMdFile">Скачать MD</button>
      <button @click="goToStep(2)" :disabled="completedStep < 1">Далее →</button>
    </div>

    <!-- Step 2 -->
    <div v-else-if="currentStep === 2">
      <h2>Шаг 2 — Очищенный Markdown</h2>
      <p v-if="noTableFound" class="warning">
        Таблица спецификации не найдена автоматически. Отредактируйте MD вручную.
      </p>
      <MdViewer v-if="cleanMd && !editing" :content="cleanMd" />
      <MdEditor v-if="editing || noTableFound" :modelValue="cleanMd" @save="saveEdited" />
      <div>
        <button @click="editing = !editing">{{ editing ? 'Отмена' : 'Редактировать' }}</button>
        <button @click="downloadMdFile">Скачать MD</button>
        <button @click="goToStep(1)">← Назад (Шаг 1)</button>
        <button @click="goToStep(3)" :disabled="completedStep < 2">Далее →</button>
      </div>
    </div>

    <!-- Step 3 -->
    <div v-else-if="currentStep === 3">
      <h2>Шаг 3 — Нормализованная спецификация</h2>
      <p v-if="session?.error_message" class="warning">{{ session.error_message }}</p>
      <SpecRowsTable :sessionId="sessionId" />
      <div>
        <button @click="downloadMdFile">Скачать MD</button>
        <button @click="goToStep(2)">← Назад (Шаг 2)</button>
        <button @click="handleFinish">Завершить</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import WizardSteps from '@/components/WizardSteps.vue'
import MdViewer from '@/components/MdViewer.vue'
import MdEditor from '@/components/MdEditor.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import SpecRowsTable from '@/components/SpecRowsTable.vue'
import * as api from '@/api/sessions'
import client from '@/api/client'

const route = useRoute()
const router = useRouter()
const sessionId = Number(route.params.id)

const session = ref<any>(null)
const rawMd = ref('')
const cleanMd = ref('')
const currentStep = ref(1)
const editing = ref(false)
const noTableFound = ref(false)
const confirmOpen = ref(false)
let pendingStep = 1

const completedStep = computed(() => {
  const statusMap: Record<string, number> = { stage1: 1, stage2: 2, stage3: 3, done: 3 }
  return statusMap[session.value?.status] ?? 0
})

onMounted(async () => {
  await loadSession()
  if (completedStep.value >= 1) currentStep.value = Math.min(completedStep.value + 1, 3)
})

async function loadSession() {
  const resp = await client.get(`/specs/sessions/${sessionId}`)
  session.value = resp.data
  if (completedStep.value >= 1) {
    const raw = await client.get(`/specs/sessions/${sessionId}/md/raw`)
    rawMd.value = raw.data.content
  }
  if (completedStep.value >= 2) {
    const clean = await client.get(`/specs/sessions/${sessionId}/md/clean`)
    cleanMd.value = clean.data.content
    noTableFound.value = !cleanMd.value
  }
}

async function goToStep(step: number) {
  if (step < currentStep.value && completedStep.value >= currentStep.value) {
    pendingStep = step
    confirmOpen.value = true
    return
  }
  if (step > completedStep.value) {
    // Run the stage
    const result = await api.runStage(sessionId, step)
    await loadSession()
    if (result.status === `stage${step}` || result.status === 'stage2' || result.status === 'stage3') {
      currentStep.value = step
    }
  } else {
    currentStep.value = step
  }
}

async function doRerun() {
  confirmOpen.value = false
  await api.rerun(sessionId, pendingStep)
  await loadSession()
  currentStep.value = pendingStep
}

async function saveEdited(content: string) {
  await api.saveCleanMd(sessionId, content)
  cleanMd.value = content
  noTableFound.value = false
  editing.value = false
  await loadSession()
}

async function downloadMdFile() {
  const resp = await api.downloadMd(sessionId)
  const url = URL.createObjectURL(resp.data)
  const a = document.createElement('a')
  a.href = url
  a.download = `spec_${sessionId}.md`
  a.click()
}

async function handleFinish() {
  await api.finishSession(sessionId)
  router.push('/sessions')
}
</script>
```

- [ ] **Step 6: Add `GET /api/specs/sessions/{id}` endpoint to backend**

In `backend/app/api/specs.py`:
```python
@router.get("/sessions/{session_id}")
def get_session(session_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = _get_session(session_id, current_user, db)
    return {
        "id": session.id, "filename": session.filename, "status": session.status,
        "error_message": session.error_message, "created_at": session.created_at,
    }
```

- [ ] **Step 7: Verify wizard flow**

Test manually: upload xlsx → Step 1 shows raw MD → Next runs Stage 2 → Step 2 shows clean MD → Next runs Stage 3 → Step 3 shows rows table → Finish returns to sessions list.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/components/ frontend/src/views/SessionDetailView.vue backend/app/api/specs.py
git commit -m "feat: session detail wizard view with Steps 1–3 navigation"
```

---

## Task 12: Step 3 Rows Table + LLM Modal

**Files:**
- Create: `frontend/src/components/SpecRowsTable.vue`
- Create: `frontend/src/components/LlmExtractModal.vue`
- Create: `frontend/src/api/ollama.ts`

- [ ] **Step 1: Create `frontend/src/api/ollama.ts`**

```typescript
import client from './client'

export async function checkHealth() {
  return (await client.get('/ollama/health')).data
}

export async function extract(name: string) {
  return (await client.post('/ollama/extract', { name })).data
}
```

- [ ] **Step 2: Create `frontend/src/components/LlmExtractModal.vue`**

```vue
<template>
  <div v-if="open" class="modal-overlay">
    <div class="modal">
      <h3>LLM: извлечение данных</h3>
      <p><strong>Наименование:</strong> {{ name }}</p>
      <div v-if="loading">Запрос к Ollama...</div>
      <div v-else-if="parseError">
        <p class="error">Не удалось разобрать ответ LLM:</p>
        <pre>{{ rawText }}</pre>
      </div>
      <div v-else>
        <label>Артикул: <input v-model="form.article" /></label>
        <label>Производитель: <input v-model="form.manufacturer" /></label>
        <label>Тип/Марка: <input v-model="form.type_mark" /></label>
        <button @click="$emit('apply', form)" :disabled="parseError">Применить</button>
      </div>
      <button @click="$emit('close')">Закрыть</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { extract } from '@/api/ollama'

const props = defineProps<{ open: boolean; name: string }>()
const emit = defineEmits<{ apply: [{ article: string | null, manufacturer: string | null, type_mark: string | null }]; close: [] }>()

const loading = ref(false)
const parseError = ref(false)
const rawText = ref('')
const form = ref({ article: '', manufacturer: '', type_mark: '' })

watch(() => props.open, async (val) => {
  if (!val) return
  loading.value = true
  parseError.value = false
  try {
    const result = await extract(props.name)
    if (result.parsed) {
      form.value = { article: result.article ?? '', manufacturer: result.manufacturer ?? '', type_mark: result.type_mark ?? '' }
    } else {
      parseError.value = true
      rawText.value = result.raw_text
    }
  } catch {
    parseError.value = true
    rawText.value = 'Ollama недоступна'
  } finally {
    loading.value = false
  }
})
</script>
```

- [ ] **Step 3: Create `frontend/src/components/SpecRowsTable.vue`**

```vue
<template>
  <div>
    <table>
      <thead>
        <tr>
          <th>#</th><th>Наименование</th><th>Тип/Марка</th><th>Артикул</th>
          <th>Производитель</th><th>Ед.</th><th>Кол.</th><th>Раздел</th><th>LLM</th><th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.id">
          <td>{{ row.pos }}</td>
          <td><input v-model="row.name" @blur="save(row)" /></td>
          <td><input v-model="row.type_mark" @blur="save(row)" /></td>
          <td><input v-model="row.article" @blur="save(row)" /></td>
          <td><input v-model="row.manufacturer" @blur="save(row)" /></td>
          <td><input v-model="row.unit" @blur="save(row)" style="width:60px" /></td>
          <td><input v-model.number="row.qty" @blur="save(row)" type="number" style="width:60px" /></td>
          <td>
            <select v-model="row.section" @change="save(row)">
              <option value="equipment">Оборудование</option>
              <option value="products">Изделия</option>
              <option value="materials">Материалы</option>
            </select>
          </td>
          <td><button :disabled="!ollamaOk" @click="openLlm(row)">LLM</button></td>
          <td><button @click="deleteRow(row)">✕</button></td>
        </tr>
      </tbody>
    </table>
    <div class="pagination">
      <button @click="prevPage" :disabled="page === 1">←</button>
      <span>{{ page }} / {{ totalPages }}</span>
      <button @click="nextPage" :disabled="page >= totalPages">→</button>
    </div>
    <LlmExtractModal
      :open="llmOpen"
      :name="llmRow?.name ?? ''"
      @apply="applyLlm"
      @close="llmOpen = false"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { getRows, patchRow, deleteRow as apiDeleteRow } from '@/api/sessions'
import { checkHealth } from '@/api/ollama'
import LlmExtractModal from './LlmExtractModal.vue'

const props = defineProps<{ sessionId: number }>()
const rows = ref<any[]>([])
const page = ref(1)
const total = ref(0)
const PAGE_SIZE = 100
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))
const ollamaOk = ref(false)
const llmOpen = ref(false)
const llmRow = ref<any>(null)

onMounted(async () => {
  await loadRows()
  const health = await checkHealth()
  ollamaOk.value = health.status === 'ok' && health.model_loaded
})

async function loadRows() {
  const data = await getRows(props.sessionId, page.value)
  rows.value = data.rows
  total.value = data.total
}

async function save(row: any) {
  await patchRow(props.sessionId, row.id, {
    name: row.name, type_mark: row.type_mark, article: row.article,
    manufacturer: row.manufacturer, unit: row.unit, qty: row.qty, section: row.section
  })
}

async function deleteRow(row: any) {
  await apiDeleteRow(props.sessionId, row.id)
  await loadRows()
}

function openLlm(row: any) { llmRow.value = row; llmOpen.value = true }

async function applyLlm(data: any) {
  Object.assign(llmRow.value, data)
  await save(llmRow.value)
  llmOpen.value = false
}

async function prevPage() { if (page.value > 1) { page.value--; await loadRows() } }
async function nextPage() { if (page.value < totalPages.value) { page.value++; await loadRows() } }
</script>
```

- [ ] **Step 4: Verify end-to-end**

Test the full flow with a real xlsx file from `input_data/text/xlsx/`. Verify:
- Table renders with correct rows
- Inline editing saves (blur triggers save)
- LLM button disabled when Ollama not running
- LLM button opens modal with suggested values when Ollama is running
- Delete row re-numbers remaining rows
- Pagination works for large specs

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/SpecRowsTable.vue frontend/src/components/LlmExtractModal.vue frontend/src/api/ollama.ts
git commit -m "feat: Step 3 rows table with inline editing, delete, pagination, and LLM modal"
```

---

## Task 13: Settings View

**Files:**
- Create: `frontend/src/api/settings.ts`
- Create: `frontend/src/stores/settings.ts` (Ollama health with 30s TTL cache)
- Create: `frontend/src/views/SettingsView.vue`
- Create: `frontend/src/components/OllamaStatus.vue`

- [ ] **Step 1: Create `frontend/src/api/settings.ts`**

```typescript
import client from './client'
export const getSettings = async () => (await client.get('/settings')).data
export const updateSettings = async (data: object) => (await client.put('/settings', data)).data
```

- [ ] **Step 1b: Create `frontend/src/stores/settings.ts` with 30s health cache**

```typescript
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { checkHealth as apiHealth } from '@/api/ollama'

export const useSettingsStore = defineStore('settings', () => {
  const health = ref<any>(null)
  let lastChecked = 0
  const TTL_MS = 30_000

  async function checkHealth(force = false) {
    if (!force && Date.now() - lastChecked < TTL_MS && health.value) return health.value
    health.value = await apiHealth()
    lastChecked = Date.now()
    return health.value
  }

  return { health, checkHealth }
})
```

Use `useSettingsStore().checkHealth()` in `SpecRowsTable.vue` and `SettingsView.vue` instead of calling `checkHealth()` directly — this provides the 30s cache and also re-checks before each LLM call (with `force = true` on failure).

- [ ] **Step 2: Create `frontend/src/components/OllamaStatus.vue`**

```vue
<template>
  <span :class="['status-badge', status]">
    {{ label }}
  </span>
</template>
<script setup lang="ts">
import { computed } from 'vue'
const props = defineProps<{ health: { status: string; model_loaded: boolean; model: string } | null }>()
const status = computed(() => {
  if (!props.health) return 'unknown'
  if (props.health.status !== 'ok') return 'error'
  if (!props.health.model_loaded) return 'warning'
  return 'ok'
})
const label = computed(() => {
  if (!props.health) return '...'
  if (props.health.status !== 'ok') return 'Ollama недоступна'
  if (!props.health.model_loaded) return `Модель ${props.health.model} не загружена`
  return `OK — ${props.health.model}`
})
</script>
```

- [ ] **Step 3: Create `frontend/src/views/SettingsView.vue`**

```vue
<template>
  <div>
    <h1>Настройки Ollama</h1>
    <OllamaStatus :health="health" />
    <button @click="checkHealth">Проверить соединение</button>
    <form @submit.prevent="save">
      <label>URL: <input v-model="form.ollama_url" /></label>
      <label>Порт: <input v-model.number="form.ollama_port" type="number" /></label>
      <label>Модель: <input v-model="form.ollama_model" /></label>
      <button type="submit">Сохранить</button>
    </form>
    <p v-if="saved" class="success">Сохранено</p>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import OllamaStatus from '@/components/OllamaStatus.vue'
import { getSettings, updateSettings } from '@/api/settings'
import { checkHealth as apiHealth } from '@/api/ollama'

const form = ref({ ollama_url: 'http://localhost', ollama_port: 11434, ollama_model: 'llama3' })
const health = ref<any>(null)
const saved = ref(false)

onMounted(async () => {
  form.value = await getSettings()
  await checkHealth()
})

async function checkHealth() {
  health.value = await apiHealth()
}

async function save() {
  await updateSettings(form.value)
  saved.value = true
  setTimeout(() => saved.value = false, 2000)
}
</script>
```

- [ ] **Step 4: Add settings link to App.vue navigation**

```vue
<!-- In App.vue -->
<nav>
  <router-link to="/sessions">Спецификации</router-link>
  <router-link to="/settings">Настройки</router-link>
  <button @click="auth.logout">Выйти</button>
</nav>
<router-view />
```

- [ ] **Step 5: Verify settings page**

Open `/settings`. Check that health status shows, settings save, form pre-fills on reload.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/views/SettingsView.vue frontend/src/components/OllamaStatus.vue frontend/src/api/settings.ts frontend/src/App.vue
git commit -m "feat: settings view with Ollama health check and model configuration"
```

---

## Final Verification

- [ ] **Run full backend test suite**

```bash
cd backend && pytest tests/ -v --tb=short
```
Expected: all tests pass.

- [ ] **End-to-end smoke test with real files**

Test with each of the 4 xlsx files in `input_data/text/xlsx/`:
- ЭОМ 1.xlsx (6-column, no header)
- АИС 1.xlsx (multi-table with stamp)
- ЭОМ3.xlsx (with section sub-headers)
- ЭОМ_2.xlsx (20-column GOST format)

Verify each produces meaningful rows after Stage 3.

- [ ] **Final commit**

```bash
git add .
git commit -m "feat: complete pipeline stages 1-3 — xlsx upload, MD cleaning, GOST normalization, Vue 3 wizard UI"
```
