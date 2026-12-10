# API & WebSocket Protocol Documentation

Base URL: `http://localhost:8080`

## HTTP Endpoints

| Method | Path       | Description                        |
|--------|------------|------------------------------------|
| GET    | `/`        | Home page (`static/index.html`)    |
| GET    | `/about`   | About page (`static/about.html`)   |
| GET    | `/chat`    | Chat page UI (`static/chat.html`)  |
| POST   | `/submit`  | Form handler (url-encoded body)    |
| GET    | `/ws`      | WebSocket upgrade endpoint         |
| GET    | `/*`       | Static files from `static/` (css, js, uploads) |

### POST /submit

Content-Type: `application/x-www-form-urlencoded`

```
curl -i -X POST -d "name=Rahul&message=Hello" http://localhost:8080/submit
```

Response: `200 OK` with an HTML page echoing the submitted fields.

### Headers Parsed

- `Host`
- `Content-Length`
- `Connection` (`keep-alive` / `close`)
- `Content-Type`
- `Upgrade`, `Sec-WebSocket-Key`, `Sec-WebSocket-Version` (WebSocket)

### Status Codes

| Code | Meaning             | When                                   |
|------|---------------------|----------------------------------------|
| 200  | OK                  | Successful request                     |
| 101  | Switching Protocols | WebSocket handshake accepted           |
| 303  | See Other           | Redirects                              |
| 400  | Bad Request         | Malformed request line/headers/body    |
| 404  | Not Found           | Unknown path                           |
| 405  | Method Not Allowed  | Wrong method for a known path          |
| 429  | Too Many Requests   | Rate limit exceeded (> 60 req / 10s)   |
| 500  | Internal Server Error | Unhandled handler exception           |

### Keep-Alive

- HTTP/1.1 connections are persistent by default (`Connection: keep-alive`),
  idle timeout 30 seconds.
- HTTP/1.0 connections need explicit `Connection: keep-alive`.
- `Connection: close` always closes the connection after the response.

## WebSocket Protocol (`ws://localhost:8080/ws`)

### 1. Handshake

Browser sends:

```
GET /ws HTTP/1.1
Host: localhost:8080
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
```

Server replies:

```
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

Accept key computation:

```
accept = base64( sha1( sec-websocket-key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11" ) )
```

After the 101 response, both sides exchange RFC 6455 frames. Client frames are
masked; server frames are not. Text frames carry JSON messages.

### 2. JSON Message Schema

All messages are JSON objects with a `type` field.

#### Client → Server

```json
{"type": "join",     "username": "Rahul",  "room": "general"}
{"type": "message",  "text": "Hi Priya"}
{"type": "typing"}
{"type": "dm",       "to": "Priya",        "text": "hello privately"}
{"type": "history",  "room": "general"}
{"type": "users",    "room": "general"}
{"type": "ping"}
```

#### Server → Client

```json
{"type": "welcome",  "username": "Rahul", "room": "general", "rooms": ["general","random","help"]}
{"type": "message",  "from": "Rahul", "room": "general", "text": "Hi Priya", "time": 1700000000.0, "bot": false}
{"type": "system",   "text": "Rahul joined the room.", "time": 1700000000.0}
{"type": "users",    "room": "general", "users": ["Priya", "Rahul"]}
{"type": "history",  "room": "general", "messages": [ ...last 50 messages... ]}
{"type": "typing",   "username": "Rahul", "room": "general"}
{"type": "dm",       "from": "Rahul", "to": "Priya", "text": "hello", "time": 1700000000.0}
{"type": "pong",     "time": 1700000000.0}
{"type": "error",    "text": "Username already taken. Pick another one."}
```

### 3. Rooms

Available rooms: `general`, `random`, `help`.
A client joins exactly one room with `join`. Re-sending `join` with another
room switches rooms (the server announces the leave/join to both rooms).

### 4. Typing Indicator

Send `{"type": "typing"}` while the user types. The server broadcasts
`{"type": "typing", "username": ...}` to everyone else in the room.

### 5. Private DM

`{"type": "dm", "to": "<username>", "text": "..."}` is delivered only to the
target and echoed to the sender. Sending a DM to `Bot` talks to the AI bot.
If the target is offline the sender gets an `error` message.

### 6. Message History

The last 50 messages per room are kept in memory and sent to every client on
`join` and on `{"type": "history"}` requests.

### 7. Ping / Pong Keep-Alive

- WebSocket level: the server sends a ping frame every 15 seconds; browsers
  answer with pong frames automatically. Clients that stay silent for 60
  seconds are disconnected.
- JSON level: `{"type": "ping"}` is answered with `{"type": "pong"}`.

### 8. AI Auto-Reply Bot (Rule Based)

Triggered when a room message contains `@bot`, `bot` or starts with `!`, or is
a question matching a known topic (HTTP, WebSocket, handshake, keep-alive,
threads, GET vs POST, status codes, team). The bot replies in the room as user
`"Bot"` with `"bot": true`. DMs to `Bot` are answered in private.

Example:

```
Rahul: @bot what is websocket?
Bot:   WebSocket gives a live two-way connection after an HTTP Upgrade
       handshake. That is why chat messages appear instantly without
       refreshing the page.
```
