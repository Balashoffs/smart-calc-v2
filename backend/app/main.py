from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, specs, ollama, settings as settings_router
from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.upload_dir.mkdir(exist_ok=True)
    yield


app = FastAPI(title="SmartCalc v2", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(specs.router, prefix="/api/specs", tags=["specs"])
app.include_router(ollama.router, prefix="/api/ollama", tags=["ollama"])
app.include_router(settings_router.router, prefix="/api/settings", tags=["settings"])
