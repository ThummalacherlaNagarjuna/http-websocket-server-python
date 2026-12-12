
import html
import mimetypes
import os
import time
from pathlib import Path
from urllib.parse import unquote

from .http import (
    Response,
    html_response,
    json_response,
    error_response
)

from .security import SecurityManager, validate_request


def build_router(
    root,
    hub,
    logger,
    metrics=None,
    load_balancer=None
):
    static = (Path(root) / "static").resolve()

    security = SecurityManager(
        limit=int(os.getenv("HTTP_RATE_LIMIT", "60")),
        window=int(os.getenv("HTTP_RATE_WINDOW", "10")),
        violation_limit=int(os.getenv("HTTP_VIOLATION_LIMIT", "3")),
        block_seconds=int(os.getenv("HTTP_BLOCK_SECONDS", "60"))
    )

    started = time.time()

    def dispatch(req):

        allowed, retry_after, reason = security.check(req.client)

        if not allowed:
            response = error_response(429, reason)
            response.headers["Retry-After"] = str(retry_after)

            if logger:
                logger.warning(
                    "Rate limit triggered for %s: %s",
                    req.client,
                    reason,
                    extra={
                        "event": "rate_limit",
                        "details": {"client": req.client}
                    }
                )

            return response

        valid, status, message = validate_request(req)

        if not valid:
            if logger:
                logger.warning(
                    "Invalid request from %s: %s",
                    req.client,
                    message,
                    extra={
                        "event": "invalid_request",
                        "details": {"client": req.client}
                    }
                )

            return error_response(status, message)

        path = req.path

        # HOME
        if path in ("/", "/index.html"):
            return serve_file(static / "index.html")

        # ABOUT
        if path in ("/about", "/about.html"):
            return serve_file(static / "about.html")

        # CHAT
        if path in ("/chat", "/chat.html"):
            return serve_file(static / "chat.html")

        # PLAYGROUND PAGE
        if path in ("/playground", "/playground.html"):
            return serve_file(static / "playground.html")

        # DASHBOARD
        if path in ("/dashboard", "/dashboard.html"):
            return serve_file(static / "dashboard.html")

        # HEALTH
        if path == "/health":
            return json_response({
                "status": "healthy",
                "service": "networklab",
                "time": time.time()
            })

        # READINESS
        if path == "/ready":
            return json_response({"ready": True})

        # METRICS
        if path in ("/metrics", "/api/metrics"):
            if metrics:
                return json_response(metrics.snapshot())

            return json_response({
                "status": "metrics unavailable"
            })

        # APPLICATION STATISTICS
        if path == "/api/stats":
            return json_response({
                "http": metrics.snapshot() if metrics else {},
                "websocket": hub.stats(),
                "security": security.stats(),
                "load_balancer": (
                    load_balancer.stats()
                    if load_balancer else {}
                ),
                "uptime_seconds": round(time.time() - started, 2)
            })

        # SECURITY STATISTICS
        if path == "/api/security":
            return json_response({
                "status": "active",
                "configuration": {
                    "rate_limit": security.limit,
                    "window_seconds": security.window,
                    "violation_limit": security.violation_limit,
                    "block_seconds": security.block_seconds
                },
                "statistics": security.stats()
            })

        # LOG STATISTICS
        if path == "/api/logs/stats":
            if req.method != "GET":
                return error_response(405, "GET required")

            store = getattr(logger, "log_store", None)

            if store is None:
                return json_response({
                    "error": "Log store unavailable"
                }, 503)

            return json_response(store.stats())

        # LOG SEARCH AND FILTERING
        if path == "/api/logs":
            if req.method != "GET":
                return error_response(405, "GET required")

            store = getattr(logger, "log_store", None)

            if store is None:
                return json_response({
                    "error": "Log store unavailable"
                }, 503)

            query = req.query

            def get_param(name, default=""):
                values = query.get(name, [default])
                return values[0] if values else default

            level = get_param("level").upper()
            event = get_param("event")
            keyword = get_param("keyword")

            if level and level not in (
                "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"
            ):
                return error_response(400, "Invalid log level")

            try:
                limit = int(get_param("limit", "100"))
            except (ValueError, TypeError):
                return error_response(400, "Invalid limit")

            if not 1 <= limit <= 500:
                return error_response(
                    400,
                    "Limit must be between 1 and 500"
                )

            logs = store.search(
                level=level or None,
                event=event or None,
                keyword=keyword or None,
                limit=limit
            )

            return json_response({
                "count": len(logs),
                "filters": {
                    "level": level,
                    "event": event,
                    "keyword": keyword,
                    "limit": limit
                },
                "logs": logs
            })

        # CHAT ROOMS
        if path == "/api/rooms":
            return json_response({
                "rooms": ["general", "random", "help"],
                "online": hub.stats()["room_counts"]
            })

        # API PLAYGROUND
        if path == "/api/playground":
            if req.method != "POST":
                return error_response(
                    405,
                    "Use POST with a JSON object"
                )

            try:
                payload = req.json()

                if not isinstance(payload, dict):
                    return error_response(
                        400,
                        "JSON body must be an object"
                    )

            except Exception as exc:
                return error_response(400, str(exc))

            return json_response({
                "received": payload,
                "method": req.method,
                "path": path
            })

        # FORM SUBMISSION
        if path == "/submit" and req.method == "POST":
            form = req.form

            name = html.escape(
                form.get("name", [""])[0][:100]
            )

            msg = html.escape(
                form.get("message", [""])[0][:1000]
            )

            return html_response(
                f"<h1>Submitted</h1>"
                f"<p>{name}</p>"
                f"<p>{msg}</p>"
                f"<a href='/'>Home</a>"
            )

        # STATIC FILES
        if path.startswith("/static/"):
            rel = unquote(path[len("/static/"):])
            candidate = (static / rel).resolve()

            if not candidate.is_relative_to(static):
                return error_response(403, "Forbidden")

            if candidate.is_file():
                content_type = (
                    mimetypes.guess_type(str(candidate))[0]
                    or "application/octet-stream"
                )

                return Response(
                    200,
                    candidate.read_bytes(),
                    content_type
                )

        # LOAD BALANCER
        if path == "/api/load-balancer":
            if load_balancer is not None:
                return json_response(load_balancer.stats())

            return json_response({
                "status": "load balancer unavailable"
            }, 503)

        return error_response(404, "Not Found")

    return dispatch


def serve_file(path):
    if not path.is_file():
        return error_response(404, "File not found")

    return Response(
        200,
        path.read_bytes(),
        "text/html; charset=utf-8"
    )
