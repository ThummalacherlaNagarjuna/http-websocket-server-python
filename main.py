import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from internal.httpserver.router import create_router
from internal.httpserver.server import HTTPServer
from internal.middleware.logging import AccessLogger
from internal.middleware.ratelimit import RateLimiter
from internal.websocket.handler import WebSocketHandler
from internal.websocket.hub import Hub

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
LOGS_DIR = os.path.join(BASE_DIR, "logs")


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))

    os.makedirs(LOGS_DIR, exist_ok=True)
    logger = AccessLogger(os.path.join(LOGS_DIR, "access.log"))
    request_limiter = RateLimiter(max_requests=60, window_seconds=10.0)
    message_limiter = RateLimiter(max_requests=8, window_seconds=3.0)

    hub = Hub(logger=logger, msg_limiter=message_limiter)
    hub.start()

    router = create_router(STATIC_DIR)
    ws_handler = WebSocketHandler(hub)

    server = HTTPServer(host, port, router, logger, request_limiter, ws_handler)

    print("=" * 62)
    print("  HTTP Server From Scratch + WebSocket Chat  (Python edition)")
    print("=" * 62)
    print("  Home     : http://localhost:%d/" % port)
    print("  About    : http://localhost:%d/about" % port)
    print("  Chat     : http://localhost:%d/chat" % port)
    print("  WebSocket: ws://localhost:%d/ws" % port)
    print("  Logs     : logs/access.log")
    print("  Stop     : Ctrl+C")
    print("=" * 62)

    server.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.stop()
        logger.close()


if __name__ == "__main__":
    main()
