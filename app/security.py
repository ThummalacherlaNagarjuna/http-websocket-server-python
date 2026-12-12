
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlsplit


class SecurityManager:
    """
    Thread-safe security manager.

    Features:
    1. Per-IP rate limiting
    2. Temporary IP blocking
    3. Violation tracking
    4. Security statistics
    """

    def __init__(
        self,
        limit=60,
        window=10,
        violation_limit=3,
        block_seconds=60
    ):
        self.limit = max(1, limit)
        self.window = max(1, window)
        self.violation_limit = max(1, violation_limit)
        self.block_seconds = max(1, block_seconds)

        self.requests = defaultdict(deque)
        self.violations = defaultdict(int)
        self.blocked = {}

        self.lock = threading.Lock()

    # ==========================================
    # PER-IP RATE LIMITING
    # ==========================================

    def check(self, ip):
        now = time.monotonic()

        with self.lock:

            # Check temporary IP block
            blocked_until = self.blocked.get(ip, 0)

            if blocked_until > now:
                retry_after = max(
                    1,
                    int(blocked_until - now) + 1
                )

                return (
                    False,
                    retry_after,
                    "IP temporarily blocked"
                )

            # Remove expired block
            if blocked_until:
                self.blocked.pop(ip, None)
                self.violations[ip] = 0

            # Get request history
            history = self.requests[ip]

            # Remove expired requests
            while history and now - history[0] >= self.window:
                history.popleft()

            # Check request limit
            if len(history) >= self.limit:

                self.violations[ip] += 1

                # Temporarily block repeated offenders
                if self.violations[ip] >= self.violation_limit:

                    self.blocked[ip] = (
                        now + self.block_seconds
                    )

                    return (
                        False,
                        self.block_seconds,
                        "IP temporarily blocked"
                    )

                retry_after = max(
                    1,
                    int(
                        self.window -
                        (now - history[0])
                    ) + 1
                )

                return (
                    False,
                    retry_after,
                    "Rate limit exceeded"
                )

            # Allow request
            history.append(now)

            return True, 0, "Allowed"

    # ==========================================
    # CHECK IP BLOCK STATUS
    # ==========================================

    def is_blocked(self, ip):
        with self.lock:
            return (
                self.blocked.get(ip, 0)
                > time.monotonic()
            )

    # ==========================================
    # SECURITY STATISTICS
    # ==========================================

    def stats(self):
        with self.lock:
            now = time.monotonic()

            active_blocks = sum(
                1
                for until in self.blocked.values()
                if until > now
            )

            return {
                "tracked_ips": len(self.requests),
                "blocked_ips": active_blocks,
                "rate_limit": self.limit,
                "window_seconds": self.window,
                "violation_limit": self.violation_limit,
                "block_seconds": self.block_seconds
            }


# ==============================================
# HTTP REQUEST VALIDATION
# ==============================================

def validate_request(req):
    """
    Validate incoming HTTP requests.

    Checks:
    - HTTP method
    - Request path
    - Header count and size
    - Request body type and size
    """

    # ==========================================
    # 1. METHOD VALIDATION
    # ==========================================

    allowed_methods = {
        "GET",
        "HEAD",
        "POST",
        "OPTIONS"
    }

    if req.method not in allowed_methods:
        return (
            False,
            405,
            "Method not allowed"
        )

    # ==========================================
    # 2. PATH VALIDATION
    # ==========================================

    path = req.path

    if not isinstance(path, str):
        return (
            False,
            400,
            "Invalid request path"
        )

    if not path.startswith("/"):
        return (
            False,
            400,
            "Invalid request path"
        )

    if len(path) > 2048:
        return (
            False,
            414,
            "Request path too long"
        )

    if "\x00" in path or "\\" in path:
        return (
            False,
            400,
            "Invalid characters in request path"
        )

    try:
        parsed = urlsplit(path)

        if parsed.scheme or parsed.netloc:
            return (
                False,
                400,
                "Invalid request target"
            )

    except ValueError:
        return (
            False,
            400,
            "Invalid request target"
        )

    # ==========================================
    # 3. HEADER VALIDATION
    # ==========================================

    headers = getattr(req, "headers", {})

    if not isinstance(headers, dict):
        return (
            False,
            400,
            "Invalid headers"
        )

    if len(headers) > 100:
        return (
            False,
            431,
            "Too many headers"
        )

    for name, value in headers.items():

        if not isinstance(name, str):
            return (
                False,
                400,
                "Invalid header name"
            )

        if not isinstance(value, str):
            return (
                False,
                400,
                "Invalid header value"
            )

        if len(name) > 256 or len(value) > 8192:
            return (
                False,
                431,
                "Header too large"
            )

    # ==========================================
    # 4. BODY VALIDATION
    # ==========================================

    body = getattr(req, "body", b"")

    if not isinstance(body, bytes):
        return (
            False,
            400,
            "Invalid request body"
        )

    MAX_REQUEST_BODY = 1024 * 1024

    if len(body) > MAX_REQUEST_BODY:
        return (
            False,
            413,
            "Request body too large"
        )

    # ==========================================
    # 5. REQUEST VALID
    # ==========================================

    return (
        True,
        200,
        "Valid"
    )
