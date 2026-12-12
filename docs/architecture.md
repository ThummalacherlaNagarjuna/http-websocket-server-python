# Architecture

1. `main.py` constructs the database, chat hub, router and raw TCP listener.
2. `app/http.py` parses HTTP requests and serializes responses.
3. `app/server.py` accepts TCP connections and routes WebSocket upgrades.
4. `app/router.py` serves pages, static files and JSON monitoring APIs.
5. `app/hub.py` implements the WebSocket handshake, frame handling, room messaging and DMs.
6. `app/database.py` persists messages in SQLite.
7. `static/` contains the browser UI and monitoring page.

## Data flow
Browser → TCP socket → HTTP parser → router → response.
For `/ws`, the server performs the RFC 6455 handshake, then reads masked client frames and dispatches JSON chat events.

## Concurrency
The listener creates a daemon thread per connection. Shared hub and SQLite state use locks. This is suitable for a small educational demonstration, not high-scale production deployment.
