import logging
import time
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import config
from .database import get_db
from .routers import accounts, cart, catalog, orders

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("quickkart")

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

app = FastAPI(
    title="QuickKart API",
    description="Grocery ordering: products, cart, checkout and orders. "
                "No real deliveries, and online payment is a test mode.",
    version="2.0.0",
)
for part in (catalog, accounts, cart, orders):
    app.include_router(part.router)

# The API pages load their design from a CDN, so only the shop gets the strict rule
SHOP_POLICY = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"


@app.middleware("http")
async def log_and_protect(request: Request, call_next):
    request_id = uuid.uuid4().hex[:12]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # The details go to the log. The visitor only gets a number to report.
        log.exception("request %s failed", request_id)
        response = JSONResponse(
            {"detail": f"Something went wrong on our side. Reference: {request_id}"}, status_code=500
        )
    path = request.url.path
    if not path.startswith("/static"):
        # The path only: a search text or token must not end up in the log
        log.info("%s %s %s %.0fms %s", request.method, path, response.status_code,
                 (time.perf_counter() - start) * 1000, request_id)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if path not in ("/docs", "/redoc", "/docs/oauth2-redirect"):
        response.headers["Content-Security-Policy"] = SHOP_POLICY
    if path.startswith("/static"):
        # Use the saved copy only after asking the server if it changed
        response.headers["Cache-Control"] = "no-cache"
    if path.startswith("/static/images"):
        response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@app.get("/health", tags=["Shop"])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        log.exception("health check: database not reachable")
        raise HTTPException(503, "Database not reachable")
    return {"status": "healthy"}


@app.get("/config", tags=["Shop"])
def shop_config():
    return {
        "delivery_fee": float(config.DELIVERY_FEE),
        "free_delivery_over": float(config.FREE_DELIVERY_OVER),
        "delivery_minutes": config.DELIVERY_MINUTES,
        "payment_methods": [{"id": key, "label": label} for key, label in config.PAYMENT_METHODS.items()],
    }


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/app")


@app.get("/app", include_in_schema=False)
def web_page():
    return FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-store"})


app.mount("/static", StaticFiles(directory=FRONTEND / "static"), name="static")
