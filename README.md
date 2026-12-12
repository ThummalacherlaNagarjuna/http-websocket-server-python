# NetworkLab — HTTP Server From Scratch + WebSocket Chat

A standard-library Python networking project using raw TCP sockets. It demonstrates HTTP request parsing, routing, WebSocket messaging, SQLite persistence, rate limiting, logging, monitoring endpoints and a responsive browser UI.

## Requirements
- Python 3.10+
- No third-party Python packages required

## Run on Windows
```powershell
py main.py
```
Or double-click `run_windows.bat`.

Open:
- Home: http://localhost:8080/
- About: http://localhost:8080/about
- Chat: http://localhost:8080/chat
- Monitoring: http://localhost:8080/static/dashboard.html

## API endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| GET | `/ready` | Readiness check |
| GET | `/metrics` | Basic service metrics |
| GET | `/api/stats` | WebSocket counters and uptime |
| GET | `/api/rooms` | Chat room information |
| POST | `/api/playground` | JSON request/response playground |
| GET | `/api/load-balancer` | Single-node round-robin demo metadata |
| GET | `/ws` | WebSocket upgrade |

## Features
- HTTP/1.0 and HTTP/1.1 parsing, keep-alive, content-length and chunked request bodies.
- WebSocket RFC 6455 handshake, text frames, ping/pong, room chat and direct messages.
- SQLite room/DM history with WAL mode and indexes.
- Request/body limits, basic per-IP rate limiting and safe text rendering.
- Rotating logs, health endpoints and a live browser monitoring page.
- Dockerfile, Compose configuration and GitHub Actions tests.

## Tests
```powershell
py -m unittest discover -s tests -v
```

## Docker
```bash
docker compose up --build
```

## Important limitations
This is an educational project, not a production-ready public server. TLS termination, authentication, distributed rate limiting, a real multi-node reverse proxy and full WebSocket fragmentation support are not included. The load-balancer endpoint documents a single-node demo rather than forwarding traffic to multiple backends.
