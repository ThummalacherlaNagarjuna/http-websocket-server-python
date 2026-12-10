# HTTP Server From Scratch + WebSocket Chat Server (Python)

**Software-only project | Python 3.10+ | Team of 3**

This project contains two connected components:
1. A small HTTP/1.0 and HTTP/1.1 server implemented over raw TCP sockets.
2. A WebSocket chat server implemented over the same TCP connection, including the RFC 6455 handshake and frame handling.

No Flask, Django, FastAPI, `http.server`, or third-party WebSocket package is used. The implementation uses Python's standard library only.

## Requirements

- Python 3.10 or newer (Python 3.12/3.13 recommended)
- VS Code (recommended editor; not a compiler)
- A modern browser
- Optional: `curl` for command-line testing

No `pip install` is required. `requirements.txt` is intentionally empty of third-party packages.

## Run on Windows (VS Code / PowerShell)

1. Extract `http-websocket-suite-python.zip`.
2. Open the extracted `http-websocket-suite` folder in VS Code.
3. Open **Terminal → New Terminal**.
4. Check Python:

   ```powershell
   py --version
   ```

   If `py` is not recognized, install Python from https://www.python.org/downloads/ and enable **Add Python to PATH** during installation.

5. Start the server:

   ```powershell
   py main.py
   ```

   Or double-click `run_windows.bat`.

6. Open these addresses:

   - Home: http://localhost:8080/
   - About: http://localhost:8080/about
   - Chat: http://localhost:8080/chat

7. Open `/chat` in two browser tabs, choose different usernames, and test live chat, rooms, typing, and private messages.

8. Stop the server with **Ctrl+C** in the terminal.

### If port 8080 is already in use

PowerShell:

```powershell
$env:PORT=8081
py main.py
```

Then open `http://localhost:8081/`. (The chat WebSocket uses the same port automatically.)

## Test with curl

```powershell
curl.exe -i http://localhost:8080/about
curl.exe -i -X POST -d "name=Rahul&message=Hello" http://localhost:8080/submit
curl.exe -i http://localhost:8080/not-found
```

Expected status codes: `200`, `200`, and `404`.

## Run the included unit tests

```powershell
py -m unittest discover -s tests -v
```

## Folder structure

```text
http-websocket-suite/
├── main.py
├── requirements.txt
├── run_windows.bat
├── README.md
├── internal/
│   ├── httpserver/       # TCP listener, HTTP parser, router, responses
│   ├── websocket/        # handshake, frame client, hub, rule-based bot
│   └── middleware/       # access logging and rate limiting
├── static/               # HTML, CSS, browser JavaScript
├── logs/                 # access.log is generated/appended at runtime
├── docs/                 # architecture and protocol notes
└── tests/                # small unit tests
```

## Features

### HTTP server
- Raw TCP listener using `socket`
- Request line, headers, content length and request body parsing
- GET and POST routes (`/`, `/about`, `/chat`, `/submit`)
- Static HTML, CSS and JavaScript delivery
- HTTP keep-alive
- 400, 404, 405, 413, 429 and 500 responses
- One Python thread per accepted client connection
- Access logging and basic rate limiting

### WebSocket chat
- HTTP Upgrade handshake (`101 Switching Protocols`)
- WebSocket frame parsing and writing
- Rooms: `general`, `random`, `help`
- Username and online-user list
- Room broadcast, typing indicator, private messages
- Recent message history
- Ping/Pong heartbeat
- Simple rule-based auto-reply bot (not a generative AI model)

## Team division

- **Member 1 – Core networking:** TCP listener, HTTP parsing, WebSocket handshake, frame read/write.
- **Member 2 – Application logic:** routing, forms, rooms, direct messages, bot rules, rate limiting.
- **Member 3 – Frontend and quality:** HTML/CSS/JS, browser testing, logs, documentation, demo.

## Important scope and limitations

This is an educational implementation, not a production-ready public web server. It supports a deliberately limited subset of HTTP/1.x and WebSocket behavior. It does not currently provide TLS/HTTPS, HTTP/2, HTTP/3, user authentication, persistent chat storage, or production-grade security. Do not expose it directly to the public internet.

The "AI bot" is rule-based keyword/phrase matching; it does not call an AI service.

## Viva quick answers

- **HTTP server from scratch:** Read HTTP requests from a raw TCP socket, parse them, and manually construct HTTP responses.
- **Keep-alive:** Reuse one TCP connection for more than one HTTP request.
- **Why threads?** To allow multiple client connections to be handled concurrently.
- **HTTP vs WebSocket:** HTTP is request/response; WebSocket keeps a two-way connection open.
- **Handshake:** The HTTP Upgrade exchange that switches the connection to WebSocket.
- **Hub:** Tracks connected clients and distributes room or direct messages.


## Private direct messages (DM)
After at least two users join the same room, the Online Users list shows a **DM** button beside each other user. Click it to open a private conversation. Messages are sent only to the selected user. Click **Back to room** to return to the room chat.
