
import os
from pathlib import Path


def load_env_file(path):
    """
    Load KEY=VALUE settings from a .env file.
    Existing system environment variables take priority.
    """
    path = Path(path)

    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)

        key = key.strip()
        value = value.strip()

        if not key:
            continue

        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]

        if key not in os.environ:
            os.environ[key] = value


def get_int(name, default, minimum=1, maximum=65535):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        raise ValueError(f"{name} must be an integer")

    if not minimum <= value <= maximum:
        raise ValueError(
            f"{name} must be between {minimum} and {maximum}"
        )

    return value


def get_backend_ports():
    raw = os.getenv("BACKEND_PORTS", "8081,8082,8083")

    try:
        ports = [int(port.strip()) for port in raw.split(",") if port.strip()]
    except ValueError:
        raise ValueError("BACKEND_PORTS must contain valid port numbers")

    if not ports:
        raise ValueError("At least one backend port is required")

    if len(ports) != len(set(ports)):
        raise ValueError("Backend ports must be unique")

    if any(port < 1 or port > 65535 for port in ports):
        raise ValueError("Backend ports must be between 1 and 65535")

    return ports


def get_path(name, default, root):
    value = Path(os.getenv(name, default))

    if not value.is_absolute():
        value = root / value

    return value.resolve()
