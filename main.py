
import os
import threading
from pathlib import Path

from app.config import (
    load_env_file,
    get_int,
    get_backend_ports,
    get_path
)

ROOT = Path(__file__).resolve().parent

# Load .env before creating application components.
load_env_file(ROOT / ".env")

from app.server import HTTPServer
from app.router import build_router
from app.database import ChatDatabase
from app.hub import ChatHub
from app.metrics import MetricsCollector
from app.logging_config import configure_logging
from app.load_balancer import LoadBalancer


def main():

    # Directories
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)

    # Server configuration
    host = os.getenv("HOST", "0.0.0.0")
    port = get_int("PORT", 8080)

    backend_host = os.getenv("BACKEND_HOST", "127.0.0.1")
    backend_ports = get_backend_ports()

    if port in backend_ports:
        raise ValueError("Main server port cannot be a backend port")

    health_interval = get_int(
        "HEALTH_CHECK_INTERVAL", 5, 1, 3600
    )

    # Storage configuration
    database_path = get_path(
        "DATABASE_PATH", "data/chat.db", ROOT
    )

    log_path = get_path(
        "LOG_FILE", "logs/server.log", ROOT
    )

    database_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # Logging
    logger = configure_logging(log_path)

    db = ChatDatabase(database_path)
    hub = ChatHub(db, logger)
    metrics = MetricsCollector()

    backends = [
        (backend_host, backend_port)
        for backend_port in backend_ports
    ]

    load_balancer = LoadBalancer(
        host=host,
        port=port,
        backends=backends,
        logger=logger,
        health_interval=health_interval
    )

    router = build_router(
        ROOT,
        hub,
        logger,
        metrics,
        load_balancer
    )

    servers = []

    try:

        for index, backend_port in enumerate(
            backend_ports, start=1
        ):

            server = HTTPServer(
                backend_host,
                backend_port,
                router,
                hub,
                logger,
                metrics
            )

            servers.append(server)

            thread = threading.Thread(
                target=server.serve_forever,
                name=f"http-backend-{index}",
                daemon=True
            )

            thread.start()

            logger.info(
                "Starting backend %s on port %s",
                index,
                backend_port
            )

        logger.info(
            "Starting NetworkLab with %s backends",
            len(servers)
        )

        logger.info(
            "Public address: http://localhost:%s",
            port
        )

        load_balancer.serve_forever()

    except KeyboardInterrupt:
        logger.info("Shutdown requested")

    finally:

        logger.info("Stopping load balancer")
        load_balancer.stop()

        logger.info("Stopping backend servers")

        for server in servers:
            server.stop()

        logger.info("Stopping chat hub")
        hub.stop()

        logger.info("Closing database")
        db.close()

        logger.info("NetworkLab shutdown complete")


if __name__ == "__main__":
    main()
