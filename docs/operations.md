# Operations

## Health checks
Use `GET /health` for liveness and `GET /ready` for readiness. `GET /api/stats` exposes application counters.

## Logs
Application logs are written to `logs/server.log` with rotation.

## Docker
Run `docker compose up --build`. Persistent SQLite data is mounted from `./data`.

## Load balancing
The `/api/load-balancer` route currently reports a single-node demonstration. To deploy multiple instances, place a real reverse proxy such as Nginx or HAProxy in front of independent server instances and use shared persistence/message infrastructure. The current application does not implement distributed routing.
