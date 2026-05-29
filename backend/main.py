"""FastAPI entrypoint. Run with:  uvicorn main:app --reload"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import db
import funds_13f
import scheduler as sched
from t212 import T212Error
from routes.auth_routes import router as auth_router
from routes.congress_routes import router as congress_router
from routes.earnings_routes import router as earnings_router
from routes.funds_routes import router as funds_router
from routes.research_routes import router as research_router
from routes.t212_routes import router as t212_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_schema()
    funds_13f.ensure_default_funds()
    scheduler = sched.start()
    log.info("startup complete")
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


app = FastAPI(title="trade-dash", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:4173"],  # SvelteKit dev/preview
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(t212_router)
app.include_router(congress_router)
app.include_router(funds_router)
app.include_router(earnings_router)
app.include_router(research_router)


from fastapi import Request
from fastapi.responses import JSONResponse


@app.exception_handler(T212Error)
def t212_error_handler(_: Request, exc: T212Error):
    """Surface T212 failures with the upstream status (401, 403, 429, …)
    and a structured body the FE can render."""
    status = exc.status if isinstance(exc.status, int) and exc.status >= 400 else 502
    return JSONResponse(
        status_code=status,
        content={
            "detail": {
                "source": "trading212",
                "upstream_status": exc.status,
                "url": exc.url,
                "body": exc.body,
            }
        },
    )


@app.get("/health")
def health():
    return {"ok": True}


# ── Static frontend (production) ────────────────────────────────────────────
# When the SvelteKit SPA has been built (`cd ../frontend && npm run build`),
# the backend serves it as the SPA shell. API and /health are registered
# *first* above so they take precedence over the static mount.
_FRONTEND_BUILD = Path(__file__).resolve().parent.parent / "frontend" / "build"
if _FRONTEND_BUILD.is_dir():
    app.mount(
        "/_app",
        StaticFiles(directory=_FRONTEND_BUILD / "_app", check_dir=False),
        name="frontend-assets",
    )

    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str):
        # SPA fallback: serve any static asset that exists, otherwise index.html.
        # API and /health are routed before this catch-all by FastAPI's route order.
        candidate = _FRONTEND_BUILD / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_BUILD / "index.html")

    log.info("serving frontend SPA from %s", _FRONTEND_BUILD)
else:
    log.info("no frontend build at %s — API-only mode", _FRONTEND_BUILD)
