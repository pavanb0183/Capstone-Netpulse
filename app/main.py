from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import structlog
from fastapi.responses import JSONResponse

from app.db import models as db_models
from app.db.database import Base, engine
from app.config import CORS_ORIGINS
from app.logging_config import configure_logging
from app.middleware.request_id import RequestIDMiddleware
from app.routes.devices import router
from app.routes.auth import router as auth_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


configure_logging()
logger = structlog.get_logger("netpulse.errors")

app = FastAPI(title="NetPulse", description="Persistent SQLite device monitoring API.")
app.add_middleware(RequestIDMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(request: Request, exc: DeviceAlreadyExistsError):
    logger.warning("domain_error", error_type="DeviceAlreadyExistsError", status_code=409, device_id=str(exc.args[0]) if exc.args else None)
    return JSONResponse(status_code=409, content={"detail": "Device ID already exists"})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(request: Request, exc: DeviceNotFoundError):
    logger.warning("domain_error", error_type="DeviceNotFoundError", status_code=404, device_id=str(exc.args[0]) if exc.args else None)
    return JSONResponse(status_code=404, content={"detail": "Device not found"})


Base.metadata.create_all(bind=engine)
app.include_router(router)
app.include_router(auth_router)