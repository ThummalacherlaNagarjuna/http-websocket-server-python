import socket
import threading
import time

from internal.httpserver.handler import BadRequest, parse_request
from internal.httpserver.response import Response

KEEPALIVE_TIMEOUT = 30.0
IDLE_POLL = 30.0


class HTTPServer:
    def __init__(self, host, port, router, logger, rate_limiter, ws_handler=None):
        self.host = host
        self.port = port
        self.router = router
        self.logger = logger
        self.rate_limiter = rate_limiter
        self.ws_handler = ws_handler
        self.listener = None
        self.running = False
        self.connections = 0
        self.lock = threading.Lock()

    def start(self):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind((self.host, self.port))
        self.listener.listen(128)
        self.running = True
        self.logger.log_event("server started on %s:%d" % (self.host, self.port))

    def serve_forever(self):
        if self.listener is None:
            self.start()
        while self.running:
            try:
                conn, addr = self.listener.accept()
            except OSError:
                break
            t = threading.Thread(
                target=self.handle_connection,
                args=(conn, addr),
                daemon=True,
                name="conn-%s:%d" % addr[:2],
            )
            t.start()

    def stop(self):
        self.running = False
        if self.listener is not None:
            try:
                self.listener.close()
            except OSError:
                pass

    def handle_connection(self, conn, addr):
        remote = "%s:%d" % addr[:2]
        client_ip = addr[0]
        with self.lock:
            self.connections += 1
        rfile = conn.makefile("rb")
        try:
            self._connection_loop(conn, rfile, remote, client_ip)
        except (ConnectionError, OSError):
            pass
        finally:
            try:
                rfile.close()
            except OSError:
                pass
            try:
                conn.close()
            except OSError:
                pass
            with self.lock:
                self.connections -= 1

    def _connection_loop(self, conn, rfile, remote, client_ip):
        keep_alive = True
        while keep_alive:
            conn.settimeout(IDLE_POLL)
            try:
                request = parse_request(rfile, remote)
            except socket.timeout:
                return
            except BadRequest as exc:
                resp = Response.error(exc.status, str(exc))
                conn.sendall(resp.build(keep_alive=False))
                self.logger.log(remote, "-", "-", exc.status, len(resp.body))
                return
            if request is None:
                return

            if not self.rate_limiter.allow(client_ip):
                resp = Response.error(429, "Too Many Requests - slow down")
                conn.sendall(resp.build(keep_alive=False))
                self.logger.log(remote, request.method, request.path, 429, len(resp.body))
                return

            if self.ws_handler is not None and self.ws_handler.wants_upgrade(request):
                conn.settimeout(None)
                self.logger.log(remote, request.method, request.path, 101, 0, extra="websocket-upgrade")
                self.ws_handler.handle(request, conn, rfile)
                return

            keep_alive = request.keep_alive()
            resp = self.router.dispatch(request)
            data = resp.build(version=request.version, keep_alive=keep_alive)
            conn.sendall(data)
            self.logger.log(remote, request.method, request.path, resp.status, len(resp.body))
            if not keep_alive:
                return
