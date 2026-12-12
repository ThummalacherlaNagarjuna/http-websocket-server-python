
import threading
import time
from collections import Counter, deque


class MetricsCollector:
    """Thread-safe HTTP and WebSocket monitoring metrics."""

    def __init__(self, history_size=60):
        self.lock = threading.RLock()
        self.started = time.time()

        self.requests = 0
        self.errors = 0
        self.rejected = 0

        self.active_http = 0
        self.active_websocket = 0

        self.total_response_time = 0.0
        self.max_response_time = 0.0

        self.status_codes = Counter()
        self.endpoints = Counter()

        self.recent_requests = deque(maxlen=100)
        self.history = deque(maxlen=history_size)

    def connection_opened(self, connection_type="http"):
        with self.lock:
            if connection_type == "websocket":
                self.active_websocket += 1
            else:
                self.active_http += 1

    def connection_closed(self, connection_type="http"):
        with self.lock:
            if connection_type == "websocket":
                self.active_websocket = max(
                    0, self.active_websocket - 1
                )
            else:
                self.active_http = max(
                    0, self.active_http - 1
                )

    def record_request(
        self,
        method,
        path,
        status,
        duration_ms,
        client="unknown"
    ):
        with self.lock:
            self.requests += 1

            status = int(status)
            duration_ms = max(0.0, float(duration_ms))

            self.status_codes[str(status)] += 1
            self.endpoints[f"{method} {path}"] += 1

            self.total_response_time += duration_ms
            self.max_response_time = max(
                self.max_response_time,
                duration_ms
            )

            if status >= 400:
                self.errors += 1

            if status == 429:
                self.rejected += 1

            self.recent_requests.append({
                "time": time.time(),
                "method": method,
                "path": path,
                "status": status,
                "duration_ms": round(duration_ms, 2),
                "client": client
            })

            self.history.append({
                "time": time.time(),
                "requests": self.requests,
                "errors": self.errors,
                "active_http": self.active_http,
                "active_websocket": self.active_websocket,
                "avg_response_ms": round(
                    self.total_response_time / self.requests, 2
                )
            })

    def snapshot(self):
        with self.lock:
            average = (
                self.total_response_time / self.requests
                if self.requests else 0.0
            )

            uptime = time.time() - self.started

            return {
                "uptime_seconds": round(uptime, 2),
                "requests": self.requests,
                "errors": self.errors,
                "rejected": self.rejected,
                "active_http_connections": self.active_http,
                "active_websocket_connections": self.active_websocket,
                "active_connections": (
                    self.active_http + self.active_websocket
                ),
                "average_response_ms": round(average, 2),
                "max_response_ms": round(
                    self.max_response_time, 2
                ),
                "status_codes": dict(self.status_codes),
                "top_endpoints": [
                    {"endpoint": name, "count": count}
                    for name, count in self.endpoints.most_common(10)
                ],
                "recent_requests": list(self.recent_requests),
                "history": list(self.history)
            }
