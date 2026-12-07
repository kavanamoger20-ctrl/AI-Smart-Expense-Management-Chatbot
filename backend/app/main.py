"""SpendSense AI FastAPI entrypoint (API + unified fullstack frontend serving)."""

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.routers import auth, chat, finance

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

settings = get_settings()

app = FastAPI(
    title="SpendSense AI API",
    version="1.0.0",
    description="Personal finance AI assistant backend with deterministic financial calculations.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid input parameters.",
                "details": exc.errors(),
            }
        },
    )


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok", "service": "spendsense-ai"}


app.include_router(auth.router)
app.include_router(finance.router)
app.include_router(chat.router)

# Serve bundled React SPA when backend/static/index.html exists
_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
_ASSETS_DIR = _STATIC_DIR / "assets"

if _ASSETS_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=str(_ASSETS_DIR)), name="assets")


@app.get("/", include_in_schema=False)
@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa(full_path: str = ""):
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    index_file = _STATIC_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))
    return JSONResponse(
        status_code=200,
        content={
            "service": "spendsense-ai",
            "message": "Backend running. Frontend static bundle not built yet.",
        },
    )
