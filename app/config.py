import os
from pathlib import Path


def load_env_file(path):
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

        if value[:1] in ("'", '"') and value[-1:] == value[:1]:
            value = value[1:-1]

        if key and key not in os.environ:
            os.environ[key] = value


def get_int(name, default, minimum=1, maximum=65535):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        raise ValueError(f"{name} must be an integer")

    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")

    return value


def get_backend_ports():
    raw = os.getenv("BACKEND_PORTS", "8081,8082,8083")

    try:
        ports = [int(p.strip()) for p in raw.split(",") if p.strip()]
    except ValueError:
        raise ValueError("BACKEND_PORTS must contain valid port numbers")

    if not ports:
        raise ValueError("At least one backend port is required")

    if len(ports) != len(set(ports)):
        raise ValueError("Backend ports must be unique")

    if any(p < 1 or p > 65535 for p in ports):
        raise ValueError("Backend ports must be between 1 and 65535")

    return ports


def get_path(name, default, root):
    path = Path(os.getenv(name, default))

    if not path.is_absolute():
        path = Path(root) / path

    return path.resolve()
