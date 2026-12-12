from dataclasses import dataclass, field
from urllib.parse import urlsplit, parse_qs
import json

MAX_HEADER_BYTES = 65536
MAX_BODY_BYTES = 10 * 1024 * 1024

class HTTPError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status

@dataclass
class Request:
    method: str
    target: str
    path: str
    query: dict
    version: str
    headers: dict
    body: bytes
    client: str = ""

    @property
    def keep_alive(self):
        connection = self.headers.get("connection", "").lower()
        return connection != "close" if self.version == "HTTP/1.1" else connection == "keep-alive"

    @property
    def form(self):
        from urllib.parse import parse_qs
        return parse_qs(self.body.decode("utf-8", "replace"))

    def json(self):
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise HTTPError(400, "Invalid JSON body")

def read_request(stream, client=""):
    line = stream.readline(8193)
    if not line:
        return None
    if len(line) > 8192 or not line.endswith(b"\r\n"):
        raise HTTPError(400, "Invalid request line")
    try:
        method, target, version = line.decode("iso-8859-1").strip().split()
    except ValueError:
        raise HTTPError(400, "Malformed request line")
    if version not in ("HTTP/1.0", "HTTP/1.1"):
        raise HTTPError(505, "HTTP version not supported")
    headers, total = {}, 0
    while True:
        line = stream.readline(8193)
        if not line:
            raise HTTPError(400, "Incomplete headers")
        total += len(line)
        if total > MAX_HEADER_BYTES:
            raise HTTPError(431, "Headers too large")
        if line in (b"\r\n", b"\n"):
            break
        if b":" not in line:
            raise HTTPError(400, "Malformed header")
        key, value = line.decode("iso-8859-1").split(":", 1)
        key = key.strip().lower()
        if not key or any(c.isspace() for c in key):
            raise HTTPError(400, "Invalid header name")
        headers[key] = (headers.get(key, "") + ", " + value.strip()).strip(", ")
    if version == "HTTP/1.1" and "host" not in headers:
        raise HTTPError(400, "Host header required")
    if "content-length" in headers and "transfer-encoding" in headers:
        raise HTTPError(400, "Conflicting body framing")
    length = 0
    if "transfer-encoding" in headers:
        if headers["transfer-encoding"].lower() != "chunked":
            raise HTTPError(501, "Transfer-Encoding not supported")
        chunks = bytearray()
        while True:
            size_line = stream.readline(128)
            try:
                size = int(size_line.split(b";", 1)[0].strip(), 16)
            except ValueError:
                raise HTTPError(400, "Invalid chunk size")
            if size == 0:
                while stream.readline(8193) not in (b"\r\n", b"\n", b""):
                    pass
                break
            if len(chunks) + size > MAX_BODY_BYTES:
                raise HTTPError(413, "Request body too large")
            chunk = stream.read(size)
            if len(chunk) != size or stream.read(2) != b"\r\n":
                raise HTTPError(400, "Incomplete chunk")
            chunks.extend(chunk)
        body = bytes(chunks)
    else:
        try:
            length = int(headers.get("content-length", "0"))
        except ValueError:
            raise HTTPError(400, "Invalid Content-Length")
        if length < 0:
            raise HTTPError(400, "Invalid Content-Length")
        if length > MAX_BODY_BYTES:
            raise HTTPError(413, "Request body too large")
        body = stream.read(length)
        if len(body) != length:
            raise HTTPError(400, "Incomplete request body")
    parsed = urlsplit(target)
    return Request(method.upper(), target, parsed.path or "/", parse_qs(parsed.query),
                   version, headers, body, client)

@dataclass
class Response:
    status: int = 200
    body: bytes = b""
    content_type: str = "text/plain; charset=utf-8"
    headers: dict = field(default_factory=dict)

    def wire(self, version="HTTP/1.1", keep_alive=False, head=False):
        body = self.body if isinstance(self.body, bytes) else str(self.body).encode()
        reasons = {200:"OK",201:"Created",204:"No Content",301:"Moved Permanently",
                   302:"Found",400:"Bad Request",401:"Unauthorized",403:"Forbidden",
                   404:"Not Found",405:"Method Not Allowed",408:"Request Timeout",
                   413:"Payload Too Large",415:"Unsupported Media Type",429:"Too Many Requests",
                   431:"Request Header Fields Too Large",500:"Internal Server Error",
                   501:"Not Implemented",503:"Service Unavailable",505:"HTTP Version Not Supported"}
        headers = {
            "Content-Type": self.content_type,
            "Content-Length": str(len(body)),
            "Connection": "keep-alive" if keep_alive else "close",
            "Server": "NetworkLab-Python/3.0",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            **self.headers
        }
        lines = [f"{version} {self.status} {reasons.get(self.status, 'Unknown')}"]
        for key, value in headers.items():
            if "\r" in key + str(value) or "\n" in key + str(value):
                raise ValueError("Invalid response header")
            lines.append(f"{key}: {value}")
        return ("\r\n".join(lines) + "\r\n\r\n").encode("iso-8859-1") + (b"" if head else body)

def json_response(data, status=200, headers=None):
    return Response(status, json.dumps(data).encode(), "application/json; charset=utf-8", headers or {})

def html_response(text, status=200):
    return Response(status, text.encode("utf-8"), "text/html; charset=utf-8")

def error_response(status, message):
    return json_response({"error": message, "status": status}, status)
