import re
import time
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware


SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        structlog.contextvars.clear_contextvars()

        supplied = request.headers.get("x-request-id")
        request_id = supplied if supplied and SAFE_REQUEST_ID.fullmatch(supplied) else uuid.uuid4().hex
        structlog.contextvars.bind_contextvars(request_id=request_id)

        logger = structlog.get_logger("netpulse.request")
        started = time.perf_counter()
        status_code = 500
        response = None

        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        except Exception as exc:
            logger.exception("unexpected_request_error", exception_type=type(exc).__name__)
            raise
        finally:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
            route = request.scope.get("route")
            path_template = getattr(route, "path", None) or request.url.path
            logger.info(
                "request_completed",
                method=request.method,
                path=path_template,
                status_code=status_code,
                duration_ms=elapsed_ms,
            )
            structlog.contextvars.clear_contextvars()
