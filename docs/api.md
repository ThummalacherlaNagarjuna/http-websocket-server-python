# API Reference

- `GET /health`: process liveness.
- `GET /ready`: readiness response.
- `GET /metrics`: basic HTTP and WebSocket metrics.
- `GET /api/stats`: WebSocket connection, room and message counters.
- `GET /api/rooms`: room names and online counts.
- `POST /api/playground`: echoes a JSON payload for testing request/response handling.
- `GET /api/load-balancer`: describes the single-node round-robin demo status.
- `GET /ws`: WebSocket endpoint. Send JSON messages with `type` values `join`, `message`, `typing`, `dm`, `dm_history`, and `ping`.

Example join:
```json
{"type":"join","username":"alice","room":"general"}
```
Example room message:
```json
{"type":"message","text":"Hello room"}
```
Example direct message:
```json
{"type":"dm","to":"bob","text":"Hello privately"}
```
