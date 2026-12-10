# Architecture — Folder Structure Explanation

This project is a complete Internet Protocol Suite built with raw Python
sockets. Two projects live together: an HTTP server written from scratch, and a
real-time WebSocket chat server built on top of it.

## Folder Structure

```
http-websocket-suite/
├── main.py                  Entry point, server start
├── requirements.txt         Dependencies (none - stdlib only)
├── README.md                Project info
├── internal/                Backend logic (private packages)
│   ├── httpserver/          HTTP Server From Scratch
│   │   ├── server.py        TCP listen, accept loop, thread per client (Member 1)
│   │   ├── handler.py       Request parsing: headers, body, keep-alive (Member 1)
│   │   ├── router.py        Routing: /, /about, /submit, static (Member 2)
│   │   └── response.py      Response building, status lines (Member 2)
│   ├── websocket/           WebSocket Chat
│   │   ├── hub.py           Hub: client management, broadcast, rooms, DM (Member 1+2)
│   │   ├── client.py        Client read/write loop, frames, ping/pong (Member 1)
│   │   ├── handler.py       Upgrade handshake, /ws route (Member 1)
│   │   └── bot.py           AI auto-reply bot, rule based (Member 2)
│   └── middleware/          Extra features
│       ├── logging.py       Access log (Member 3)
│       └── ratelimit.py     Rate limit / anti-spam (Member 2)
├── static/                  Frontend files (Member 3)
│   ├── index.html           Home page
│   ├── about.html           About page
│   ├── chat.html            Chat page UI
│   ├── css/style.css        All styling
│   ├── js/chat.js           WebSocket JS client
│   └── uploads/             Uploaded files (future scope)
├── logs/
│   └── access.log           Server logs
└── docs/
    ├── architecture.md      This file
    └── api.md               API and WebSocket protocol docs
```

## Request Flow

```
Browser (Client)
   |
   | 1. TCP connect :8080
   v
Python HTTP Server (socket.bind / listen)
   |
   | 2. Parse request (method, path, headers, body)
   v
Routing System -----> Static File  (static/)
   |                        |
   |                        v
   +-----> Handler      File bytes
   |
   | 3. Build response (status + headers + body)
   v
Browser Display

Chat Page -> WebSocket Upgrade -> Hub -> Broadcast to clients
```

## Layer Responsibilities

### internal/httpserver (Project 1)

- **server.py** — Opens the raw TCP socket (`socket.socket`, `bind`, `listen`).
  The accept loop spawns one `threading.Thread` per client connection (the
  Python equivalent of Go's `go handleConnection(conn)`). Each thread runs a
  keep-alive loop: parse, route, respond, repeat until the client disconnects.
- **handler.py** — Reads the request line and headers with `makefile("rb")`
  (the equivalent of Go's `bufio.Reader`). Handles `Content-Length` and
  chunked bodies, validates malformed input and raises `BadRequest` (400).
- **router.py** — Maps `(method, path)` to handler functions, serves static
  files safely (path traversal is blocked with `realpath` containment checks)
  and returns 404 / 405 pages.
- **response.py** — Builds the raw response bytes: status line, headers
  (`Content-Length`, `Connection`, `Keep-Alive`, `Date`, `Server`) and body.

### internal/websocket (Project 2)

- **handler.py** — Detects the `Upgrade: websocket` request on `/ws`,
  validates `Sec-WebSocket-Key` and `Sec-WebSocket-Version: 13`, computes
  `Sec-WebSocket-Accept = base64(sha1(key + magic GUID))` and replies
  `101 Switching Protocols`.
- **client.py** — RFC 6455 frame codec: parses FIN/opcode/mask/payload-length,
  unmasks client frames, builds unmasked server frames, handles text, close,
  ping and pong frames, and supports fragmentation.
- **hub.py** — The Hub manages every connected client, rooms (general, random,
  help), message history, online users, typing events, private DMs, and the
  heartbeat (server ping every 15s, drop after 60s without pong).
- **bot.py** — Rule-based AI auto-reply bot. Triggered by `@bot` / `bot` / `!`,
  or by questions matching known topics (HTTP, WebSocket, handshake...).

### internal/middleware

- **logging.py** — Writes Apache-style access log lines to `logs/access.log`
  and also prints them to the console. WebSocket join/leave events are logged too.
- **ratelimit.py** — Sliding-window rate limiter per IP (60 requests / 10s for
  HTTP) and per user (8 messages / 3s for chat anti-spam).

## Concurrency Model

| Go version              | Python version                    |
|-------------------------|-----------------------------------|
| `net.Listen("tcp", ...)`| `socket.socket(...).bind/listen`  |
| `go handleConnection()` | `threading.Thread(...).start()`   |
| goroutine per client    | thread per client                 |
| channels for hub        | `threading.RLock` + sets/dicts    |

Each WebSocket client lives inside its connection thread: the thread blocks on
frame reads and dispatches JSON messages to the Hub, while the Hub can write to
any client from any thread (all writes are guarded by a per-client lock).
