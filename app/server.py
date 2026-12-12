
import socket
import threading
import time

from .http import read_request, HTTPError, error_response
from .hub import WSConnection, accept_key


class HTTPServer:
    def __init__(
        self,
        host,
        port,
        router,
        hub,
        logger,
        metrics=None
    ):
        self.host = host
        self.port = port
        self.router = router
        self.hub = hub
        self.logger = logger
        self.metrics = metrics

        self.listener = None
        self.running = False

        self.lock = threading.RLock()
        self.active = set()

        self.stats = {
            "requests": 0,
            "errors": 0,
            "rejected": 0,
            "started": time.time()
        }

    def log_event(self, level, event, message, details=None):
        self.logger.log(
            level,
            message,
            extra={
                "event": event,
                "details": details or {}
            }
        )

    def serve_forever(self):
        self.listener = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        self.listener.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_REUSEADDR,
            1
        )

        self.listener.bind((self.host, self.port))
        self.listener.listen(128)
        self.listener.settimeout(1)

        self.running = True

        self.log_event(
            20,
            "server_started",
            "HTTP server started",
            {
                "host": self.host,
                "port": self.port
            }
        )

        while self.running:
            try:
                conn, addr = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            with self.lock:
                self.active.add(conn)

            if self.metrics:
                self.metrics.connection_opened("http")

            threading.Thread(
                target=self.handle,
                args=(conn, addr),
                daemon=True
            ).start()

    def handle(self, conn, addr):
        remote = f"{addr[0]}:{addr[1]}"
        stream = None
        http_metric_active = True

        try:
            conn.settimeout(30)
            stream = conn.makefile("rb")

            while self.running:
                started = time.perf_counter()

                try:
                    req = read_request(stream, addr[0])

                except HTTPError as exc:
                    response = error_response(
                        exc.status,
                        str(exc)
                    )

                    conn.sendall(response.wire())

                    duration = (
                        time.perf_counter() - started
                    ) * 1000

                    if self.metrics:
                        self.metrics.record_request(
                            "UNKNOWN",
                            "/",
                            exc.status,
                            duration,
                            addr[0]
                        )

                    with self.lock:
                        self.stats["errors"] += 1

                    self.log_event(
                        30,
                        "http_request_rejected",
                        "Invalid HTTP request",
                        {
                            "client": remote,
                            "status": exc.status,
                            "reason": str(exc)
                        }
                    )

                    break

                if req is None:
                    break

                with self.lock:
                    self.stats["requests"] += 1

                if (
                    req.path == "/ws"
                    and req.headers.get("upgrade", "").lower()
                    == "websocket"
                ):
                    if self.metrics:
                        self.metrics.connection_closed("http")

                    http_metric_active = False

                    self.websocket(
                        conn,
                        stream,
                        req,
                        addr
                    )
                    return

                req.client = addr[0]

                response = self.router(req)

                duration = (
                    time.perf_counter() - started
                ) * 1000

                keep = req.keep_alive

                conn.sendall(
                    response.wire(
                        req.version,
                        keep,
                        req.method == "HEAD"
                    )
                )

                if self.metrics:
                    self.metrics.record_request(
                        req.method,
                        req.path,
                        response.status,
                        duration,
                        addr[0]
                    )

                if response.status >= 400:
                    with self.lock:
                        self.stats["errors"] += 1

                if response.status == 429:
                    with self.lock:
                        self.stats["rejected"] += 1

                self.log_event(
                    20 if response.status < 400 else 30,
                    "http_request",
                    "HTTP request processed",
                    {
                        "client": remote,
                        "method": req.method,
                        "path": req.path,
                        "status": response.status,
                        "duration_ms": round(duration, 2)
                    }
                )

                if not keep:
                    break

        except (OSError, ConnectionError):
            self.log_event(
                20,
                "client_disconnected",
                "Client connection closed",
                {"client": remote}
            )

        except Exception:
            with self.lock:
                self.stats["errors"] += 1

            self.logger.exception(
                "Client handler failed: %s",
                remote,
                extra={
                    "event": "http_handler_error",
                    "details": {"client": remote}
                }
            )

        finally:
            if stream:
                try:
                    stream.close()
                except OSError:
                    pass

            try:
                conn.close()
            except OSError:
                pass

            with self.lock:
                self.active.discard(conn)

            if self.metrics and http_metric_active:
                self.metrics.connection_closed("http")

    def websocket(self, conn, stream, req, addr):
        key = req.headers.get("sec-websocket-key", "")
        version = req.headers.get("sec-websocket-version", "")
        upgrade = req.headers.get("connection", "").lower()

        remote = f"{addr[0]}:{addr[1]}"

        if (
            version != "13"
            or "upgrade" not in upgrade
            or not key
        ):
            self.log_event(
                30,
                "websocket_handshake_rejected",
                "Invalid WebSocket handshake",
                {"client": remote}
            )

            conn.sendall(
                error_response(
                    400,
                    "Invalid WebSocket handshake"
                ).wire(keep_alive=False)
            )
            return

        response = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Accept: "
            + accept_key(key)
            + "\r\n\r\n"
        )

        conn.sendall(response.encode("ascii"))

        client = WSConnection(
            conn,
            self.hub,
            addr
        )

        if self.metrics:
            self.metrics.connection_opened("websocket")

        self.log_event(
            20,
            "websocket_connected",
            "WebSocket connection established",
            {"client": remote}
        )

        try:
            self.hub.register(client)
            client.run()

        except Exception:
            self.logger.exception(
                "WebSocket connection failed",
                extra={
                    "event": "websocket_error",
                    "details": {"client": remote}
                }
            )

        finally:
            if self.metrics:
                self.metrics.connection_closed("websocket")

            self.log_event(
                20,
                "websocket_disconnected",
                "WebSocket connection closed",
                {"client": remote}
            )

    def stop(self):
        self.running = False

        if self.listener:
            try:
                self.listener.close()
            except OSError:
                pass

        with self.lock:
            sockets = list(self.active)

        for sock in sockets:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

            try:
                sock.close()
            except OSError:
                pass

        self.log_event(
            20,
            "server_stopped",
            "HTTP server stopped",
            {
                "host": self.host,
                "port": self.port
            }
        )
