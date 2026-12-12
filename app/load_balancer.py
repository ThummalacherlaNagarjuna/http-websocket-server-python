
import select
import socket
import threading
import time


class LoadBalancer:
    """
    TCP load balancer supporting HTTP and WebSocket traffic.

    Features:
    - Round-robin backend selection
    - HTTP health checks
    - Automatic unhealthy backend exclusion
    - Connection retry and failover
    - Bidirectional TCP forwarding
    - Per-backend connection statistics
    - Graceful shutdown
    """

    def __init__(
        self,
        host,
        port,
        backends,
        logger,
        health_interval=5
    ):
        self.host = host
        self.port = port
        self.backends = list(backends)
        self.logger = logger
        self.health_interval = max(1, health_interval)

        self.listener = None
        self.running = False

        self.lock = threading.RLock()
        self.active_sockets = set()

        self.health = {
            backend: False for backend in self.backends
        }

        self.next_index = 0

        self.counters = {
            "accepted_connections": 0,
            "forwarded_connections": 0,
            "failed_connections": 0,
            "health_checks": 0,
            "healthy_checks": 0
        }

        self.backend_connections = {
            backend: 0 for backend in self.backends
        }

    # ==========================================
    # BACKEND HEALTH CHECK
    # ==========================================

    def check_backend(self, backend):
        try:
            with socket.create_connection(
                backend,
                timeout=1.5
            ) as sock:

                sock.settimeout(2)

                request = (
                    "GET /health HTTP/1.1\r\n"
                    "Host: localhost\r\n"
                    "Connection: close\r\n\r\n"
                )

                sock.sendall(request.encode("ascii"))

                response = sock.recv(1024)

                return (
                    response.startswith(b"HTTP/1.1 200")
                    or response.startswith(b"HTTP/1.0 200")
                )

        except (OSError, socket.timeout):
            return False

    def health_check_once(self):
        for backend in self.backends:
            healthy = self.check_backend(backend)

            with self.lock:
                previous = self.health.get(backend, False)
                self.health[backend] = healthy

                self.counters["health_checks"] += 1

                if healthy:
                    self.counters["healthy_checks"] += 1

            if previous != healthy and self.logger:
                self.logger.info(
                    "Backend %s:%s is %s",
                    backend[0],
                    backend[1],
                    "HEALTHY" if healthy else "UNHEALTHY"
                )

    def health_monitor(self):
        while self.running:
            self.health_check_once()

            for _ in range(self.health_interval * 10):
                if not self.running:
                    break

                time.sleep(0.1)

    # ==========================================
    # ROUND-ROBIN BACKEND SELECTION
    # ==========================================

    def get_next_backend(self, excluded=None):
        excluded = excluded or set()

        with self.lock:
            healthy = [
                backend
                for backend in self.backends
                if self.health.get(backend, False)
                and backend not in excluded
            ]

            if not healthy:
                return None

            backend = healthy[
                self.next_index % len(healthy)
            ]

            self.next_index += 1

            return backend

    # ==========================================
    # CONNECT TO BACKEND WITH FAILOVER
    # ==========================================

    def connect_backend(self):
        attempted = set()

        while len(attempted) < len(self.backends):
            backend = self.get_next_backend(attempted)

            if backend is None:
                return None, None

            attempted.add(backend)

            try:
                upstream = socket.create_connection(
                    backend,
                    timeout=3
                )

                # Keep socket in blocking mode.
                upstream.settimeout(None)

                with self.lock:
                    self.health[backend] = True
                    self.counters["forwarded_connections"] += 1
                    self.backend_connections[backend] += 1

                if self.logger:
                    self.logger.info(
                        "Forwarding connection to %s:%s",
                        backend[0],
                        backend[1]
                    )

                return upstream, backend

            except OSError as exc:
                with self.lock:
                    self.health[backend] = False
                    self.counters["failed_connections"] += 1

                if self.logger:
                    self.logger.warning(
                        "Backend %s:%s connection failed: %s",
                        backend[0],
                        backend[1],
                        exc
                    )

        return None, None

    # ==========================================
    # ACCEPT CLIENT CONNECTIONS
    # ==========================================

    def serve_forever(self):
        self.running = True

        self.listener = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        self.listener.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_REUSEADDR,
            1
        )

        try:
            self.listener.bind((self.host, self.port))
            self.listener.listen(256)
            self.listener.settimeout(1)

            if self.logger:
                self.logger.info(
                    "Load balancer listening on %s:%s",
                    self.host,
                    self.port
                )

            self.health_check_once()

            monitor = threading.Thread(
                target=self.health_monitor,
                daemon=True
            )
            monitor.start()

            while self.running:
                try:
                    client, address = self.listener.accept()

                except socket.timeout:
                    continue

                except OSError:
                    break

                with self.lock:
                    self.active_sockets.add(client)
                    self.counters["accepted_connections"] += 1

                threading.Thread(
                    target=self.handle_client,
                    args=(client, address),
                    daemon=True
                ).start()

        finally:
            self.stop()

    # ==========================================
    # HANDLE ONE CLIENT
    # ==========================================

    def handle_client(self, client, address):
        upstream = None

        try:
            # Keep client socket in blocking mode.
            client.settimeout(None)

            upstream, backend = self.connect_backend()

            if upstream is None:
                try:
                    response = (
                        b"HTTP/1.1 503 Service Unavailable\r\n"
                        b"Content-Type: application/json\r\n"
                        b"Connection: close\r\n"
                        b"Content-Length: 40\r\n\r\n"
                        b'{"error":"No healthy backend available"}'
                    )

                    client.sendall(response)

                except OSError:
                    pass

                return

            with self.lock:
                self.active_sockets.add(upstream)

            self.proxy(client, upstream)

        except (OSError, ConnectionError):
            pass

        except Exception:
            if self.logger:
                self.logger.exception(
                    "Load balancer client error: %s",
                    address
                )

        finally:
            for sock in (client, upstream):
                if sock is None:
                    continue

                with self.lock:
                    self.active_sockets.discard(sock)

                try:
                    sock.close()
                except OSError:
                    pass

    # ==========================================
    # BIDIRECTIONAL TCP PROXY
    # ==========================================

    def proxy(self, client, upstream):
        client_open = True
        upstream_open = True

        while self.running and (
            client_open or upstream_open
        ):
            readers = []

            if client_open:
                readers.append(client)

            if upstream_open:
                readers.append(upstream)

            if not readers:
                break

            try:
                readable, _, _ = select.select(
                    readers,
                    [],
                    [],
                    1
                )

            except (OSError, ValueError):
                break

            for source in readable:
                destination = (
                    upstream if source is client else client
                )

                try:
                    data = source.recv(65536)

                    if not data:
                        if source is client:
                            client_open = False
                        else:
                            upstream_open = False

                        try:
                            destination.shutdown(socket.SHUT_WR)
                        except OSError:
                            pass

                        continue

                    destination.sendall(data)

                except (OSError, ConnectionError):
                    client_open = False
                    upstream_open = False
                    break

    # ==========================================
    # LOAD BALANCER STATISTICS
    # ==========================================

    def stats(self):
        with self.lock:
            return {
                "status": (
                    "running" if self.running else "stopped"
                ),
                "algorithm": "round-robin",
                "listen_address": (
                    f"{self.host}:{self.port}"
                ),
                "accepted_connections": (
                    self.counters["accepted_connections"]
                ),
                "forwarded_connections": (
                    self.counters["forwarded_connections"]
                ),
                "failed_connections": (
                    self.counters["failed_connections"]
                ),
                "health_checks": (
                    self.counters["health_checks"]
                ),
                "healthy_checks": (
                    self.counters["healthy_checks"]
                ),
                "backends": [
                    {
                        "host": backend[0],
                        "port": backend[1],
                        "healthy": self.health.get(
                            backend, False
                        ),
                        "connections": (
                            self.backend_connections[backend]
                        )
                    }
                    for backend in self.backends
                ]
            }

    # ==========================================
    # SHUTDOWN
    # ==========================================

    def stop(self):
        self.running = False

        if self.listener:
            try:
                self.listener.close()
            except OSError:
                pass

        with self.lock:
            sockets = list(self.active_sockets)

        for sock in sockets:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

            try:
                sock.close()
            except OSError:
                pass

        if self.logger:
            self.logger.info("Load balancer stopped")
