import datetime
import re

RULES = [
    (
        re.compile(r"\b(hi|hello|hey|namaste|hola|vanakkam)\b", re.I),
        "Hello {user}! I am the AI Bot of this chat. Ask me about HTTP, WebSocket, "
        "Keep-Alive, Handshake, or type 'help' for topics.",
    ),
    (
        re.compile(r"\bhow are you\b", re.I),
        "I am running fine on pure Python threads, {user}! How can I help you?",
    ),
    (
        re.compile(r"\bwhat is http\b|\bhttp server\b|\bhttp\b", re.I),
        "HTTP (HyperText Transfer Protocol) is how browsers and servers talk. "
        "Our server parses GET/POST requests from raw TCP sockets - no ready-made library!",
    ),
    (
        re.compile(r"\bwebsocket\b|\bws\b", re.I),
        "WebSocket gives a live two-way connection after an HTTP Upgrade handshake. "
        "That is why chat messages appear instantly without refreshing the page.",
    ),
    (
        re.compile(r"\bhandshake\b|\bupgrade\b", re.I),
        "The handshake is the introduction before live chat: browser sends an Upgrade "
        "request with a Sec-WebSocket-Key, server replies 101 Switching Protocols, "
        "then live chat starts.",
    ),
    (
        re.compile(r"\bkeep[- ]?alive\b", re.I),
        "Keep-Alive means one TCP connection carries many HTTP requests. "
        "No new connection needed for every file - faster page loads.",
    ),
    (
        re.compile(r"\bgoroutine\b|\bthread\b|\bconcurren", re.I),
        "In Go we use goroutines; in this Python version every client gets its own "
        "thread (threading.Thread), so many clients are served at the same time.",
    ),
    (
        re.compile(r"\b(get|post)\b.*\b(difference|vs|differ)\b|\bget vs post\b", re.I),
        "GET sends data in the URL and fetches pages. POST sends data in the request "
        "body - used for form submissions.",
    ),
    (
        re.compile(r"\b404\b|\b400\b|\bstatus code", re.I),
        "404 means Not Found, 400 means Bad Request. Our server sends clean error "
        "pages for both.",
    ),
    (
        re.compile(r"\b(who|what).*(made|built|created|project|team)\b|\bteam\b", re.I),
        "This project was built by a 3-member team: Core Engineer, Application "
        "Engineer, and Frontend + Testing Engineer. Only software, only code!",
    ),
    (
        re.compile(r"\b(time|date)\b.*\?", re.I),
        "Server time is {now}.",
    ),
    (
        re.compile(r"\b(bye|goodbye|see you|tata)\b", re.I),
        "Goodbye {user}! Keep exploring the Internet Protocol Suite.",
    ),
    (
        re.compile(r"\bhelp\b|\bwhat can you do\b|\btopics\b", re.I),
        "I can explain: HTTP, WebSocket, Handshake, Keep-Alive, GET vs POST, "
        "status codes, threads/concurrency, and this project. Just ask!",
    ),
]

ADDRESSED = re.compile(r"(@bot|\bbot\b|^!)", re.I)


def should_reply(text):
    if ADDRESSED.search(text):
        return True
    if "?" in text:
        return any(pattern.search(text) for pattern, _ in RULES)
    return False


def reply(text, username="friend"):
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for pattern, template in RULES:
        if pattern.search(text):
            return template.format(user=username, now=now)
    return (
        "I am a rule-based bot, {user}. I did not fully understand that. "
        "Try asking about HTTP, WebSocket, Handshake, Keep-Alive, or type 'help'."
    ).format(user=username)
