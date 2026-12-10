# HTTP Server From Scratch + WebSocket Chat Server

A lightweight HTTP server and real-time WebSocket chat application built entirely using **Python raw TCP sockets** and standard library modules.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Networking](https://img.shields.io/badge/Networking-TCP%20%7C%20HTTP%20%7C%20WebSocket-orange)
![Tests](https://img.shields.io/badge/Tests-5%20Passed-success)
![License](https://img.shields.io/badge/Project-Educational-purple)

## Project Overview

This project demonstrates how HTTP servers and WebSocket communication work internally without relying on high-level web frameworks.

It contains two major components:

1. **HTTP Server:** Handles client requests using raw TCP sockets, parses HTTP messages, routes requests, and generates responses.
2. **WebSocket Chat Server:** Supports real-time, two-way communication using the WebSocket protocol.

The project uses Python's standard library without Flask, Django, FastAPI, or third-party WebSocket frameworks.

## Key Features

### HTTP Server
- TCP socket-based server implementation.
- HTTP request-line and header parsing.
- GET and POST request handling.
- Request body and Content-Length processing.
- Route handling for `/`, `/about`, `/chat`, and `/submit`.
- Static HTML, CSS, and JavaScript delivery.
- HTTP keep-alive support.
- HTTP error responses: 400, 404, 405, 413, 429, and 500.
- Concurrent client handling using Python threads.
- Access logging and basic rate limiting.

### WebSocket Chat Server
- RFC 6455 WebSocket handshake.
- WebSocket frame parsing and writing.
- Real-time message broadcasting.
- Multiple chat rooms: General, Random, and Help.
- Usernames and online-user tracking.
- Private direct messaging (DM).
- Typing indicators.
- Recent message history.
- Ping/Pong heartbeat.
- Rule-based chatbot responses.

### Frontend
- HTML, CSS, and JavaScript interface.
- Browser-based chat application.
- Room switching and online-user display.
- Private messaging interface.

## System Architecture

```text
              Web Browser
                   |
                   | HTTP Request
                   | WebSocket Upgrade
                   v
          Python TCP Socket Server
                   |
             HTTP Request Parser
                   |
              HTTP Router
                   |
          +--------+---------+
          |                  |
          v                  v
     HTTP Responses     WebSocket Handler
          |                  |
          v                  v
     Static Files       WebSocket Hub
                             |
                   +---------+---------+
                   |         |         |
                General    Random     Help
                   |
             Private Messages
                   |
              Chat Clients
```

## Technologies Used

| Technology | Purpose |
|---|---|
| Python 3 | Server-side implementation |
| TCP Sockets | Network communication |
| HTTP/1.x | Request-response communication |
| WebSocket | Real-time communication |
| HTML | Frontend structure |
| CSS | Frontend styling |
| JavaScript | Browser-side interaction |
| Python unittest | Automated testing |
| Git and GitHub | Version control |

## Project Structure

```text
http-websocket-server-python/
|
├── main.py
├── requirements.txt
├── run_windows.bat
├── README.md
|
├── internal/
│   ├── httpserver/
│   ├── websocket/
│   └── middleware/
|
├── static/
│   ├── css/
│   ├── js/
│   └── uploads/
|
├── docs/
├── logs/
└── tests/
```

## Installation and Execution

### Requirements
- Python 3.10 or newer.
- Visual Studio Code (recommended).
- Modern web browser.
- Git (optional).

### 1. Clone the repository

```bash
git clone https://github.com/ThummalacherlaNagarjuna/http-websocket-server-python.git
```

### 2. Open the project

```bash
cd http-websocket-server-python
```

### 3. Check Python

```bash
py --version
```

### 4. Start the server

```bash
py main.py
```

No third-party package installation is required for the current implementation.

### 5. Open in your browser

| Endpoint | Description |
|---|---|
| http://localhost:8080/ | Home page |
| http://localhost:8080/about | About page |
| http://localhost:8080/chat | Chat application |

Open the chat page in multiple browser tabs with different usernames to test real-time communication.

Press `Ctrl + C` in the terminal to stop the server.

## Testing

Run the automated unit tests:

```bash
py -m unittest discover -s tests -v
```

### Current test results

| Test case | Result |
|---|---|
| HTTP GET request parsing | PASS |
| Malformed HTTP request handling | PASS |
| HTTP POST body parsing | PASS |
| HTTP response formatting | PASS |
| WebSocket handshake accept key | PASS |

**Latest test run: 5 tests passed, 0 failures.**

These tests cover selected HTTP parsing, response, and WebSocket handshake components; they do not represent complete end-to-end testing.

## Team Contributions

**Team Size: 3 Members**

| Member | Responsibility |
|---|---|
| Member 1 | TCP networking, HTTP parsing, WebSocket handshake and frames |
| Member 2 | HTTP routing, chat rooms, private messaging and chatbot logic |
| Member 3 | Frontend development, testing, logging and documentation |

Replace these role descriptions with actual member names before submission.

## Learning Outcomes

Through this project, we explored:

- How TCP socket communication works.
- How HTTP requests and responses are structured.
- How a server parses headers and request bodies.
- How WebSocket upgrades an HTTP connection.
- How real-time communication works.
- How multiple client connections can be handled concurrently.
- How to test networking components using unit tests.

## Limitations

This is an educational networking project, not a production-ready web server.

Current limitations include:

- No TLS/HTTPS support.
- No HTTP/2 or HTTP/3 support.
- No persistent database-backed chat history.
- No production-grade user authentication.
- The chatbot uses rule-based responses, not a generative AI model.
- Only a limited subset of HTTP and WebSocket functionality is implemented.

Do not expose this educational server directly to the public internet.

## Future Enhancements

- Add database-backed chat history.
- Implement secure user authentication.
- Add TLS/HTTPS support.
- Improve error handling and protocol compliance.
- Add automated integration and load testing.
- Improve chatbot capabilities.

## Viva Preparation

**1. What is a socket?**  
A socket is an endpoint used for communication between two devices over a network.

**2. What is HTTP?**  
HTTP is an application-layer protocol that follows a request-response communication model.

**3. What is WebSocket?**  
WebSocket provides persistent, bidirectional communication between a client and server.

**4. What is the WebSocket handshake?**  
It is the HTTP Upgrade process used to establish a WebSocket connection.

**5. Why are threads used?**  
Threads allow the server to handle multiple client connections concurrently.

**6. What is the difference between HTTP and WebSocket?**  
HTTP normally uses request-response communication, whereas WebSocket allows ongoing two-way communication over a persistent connection.

---

**Developed as an educational Computer Networking project using Python.**
