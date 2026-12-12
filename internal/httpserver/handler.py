import urllib.parse
from dataclasses import dataclass, field

MAX_REQUEST_LINE = 8192
MAX_HEADERS = 100
MAX_BODY = 10 * 1024 * 1024
MAX_CHUNK_TOTAL = 10 * 1024 * 1024


class BadRequest(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


@dataclass
class HTTPRequest:
    method: str
    path: str
    query_string: str
    version: str
    headers: dict = field(default_factory=dict)
    body: bytes = b""
    remote_addr: str = ""

    def header(self, name, default=None):
        return self.headers.get(name.lower(), default)

    @property
    def query(self):
        return urllib.parse.parse_qs(self.query_string)

    @property
    def form(self):
        ctype = self.header("content-type", "")
        if self.body and "application/x-www-form-urlencoded" in ctype:
            return urllib.parse.parse_qs(self.body.decode("utf-8", "replace"))
        return {}

    def keep_alive(self):
        conn = self.header("connection", "").lower()
        if self.version == "HTTP/1.0":
            return "keep-alive" in conn
        return "close" not in conn


def _read_chunked_body(rfile):
    body = b""
    while True:
        size_line = rfile.readline(MAX_REQUEST_LINE + 1)
        if not size_line:
            raise BadRequest("Truncated chunked body")
        size_text = size_line.split(b";", 1)[0].strip()
        try:
            size = int(size_text, 16)
        except ValueError:
            raise BadRequest("Bad chunk size")
        if size < 0 or len(body) + size > MAX_CHUNK_TOTAL:
            raise BadRequest("Body too large")
        if size == 0:
            while True:
                trailer = rfile.readline(MAX_REQUEST_LINE + 1)
                if not trailer or trailer in (b"\r\n", b"\n"):
                    break
            break
        chunk = rfile.read(size)
        if chunk is None or len(chunk) != size:
            raise BadRequest("Truncated chunk")
        body += chunk
        crlf = rfile.read(2)
        if crlf != b"\r\n":
            raise BadRequest("Bad chunk terminator")
    return body


def parse_request(rfile, remote_addr=""):
    line = rfile.readline(MAX_REQUEST_LINE + 1)
    if not line:
        return None
    if len(line) > MAX_REQUEST_LINE or b"\n" not in line:
        raise BadRequest("Request line too long")
    line = line.decode("latin-1").rstrip("\r\n")
    if not line:
        return None
    parts = line.split(" ")
    if len(parts) != 3:
        raise BadRequest("Malformed request line")
    method, target, version = parts
    if version not in ("HTTP/1.0", "HTTP/1.1"):
        raise BadRequest("Unsupported HTTP version")
    if not target.startswith("/") or " " in target:
        raise BadRequest("Bad request target")
    if "?" in target:
        path, query_string = target.split("?", 1)
    else:
        path, query_string = target, ""

    headers = {}
    while True:
        hline = rfile.readline(MAX_REQUEST_LINE + 1)
        if not hline or hline in (b"\r\n", b"\n"):
            break
        if len(hline) > MAX_REQUEST_LINE:
            raise BadRequest("Header line too long")
        text = hline.decode("latin-1").rstrip("\r\n")
        if ":" not in text:
            raise BadRequest("Malformed header")
        name, value = text.split(":", 1)
        name = name.strip().lower()
        value = value.strip()
        if not name:
            raise BadRequest("Empty header name")
        if name in headers:
            headers[name] = headers[name] + ", " + value
        else:
            headers[name] = value
        if len(headers) > MAX_HEADERS:
            raise BadRequest("Too many headers")

    body = b""
    transfer_encoding = headers.get("transfer-encoding", "").lower()
    if "chunked" in transfer_encoding:
        body = _read_chunked_body(rfile)
    else:
        length = headers.get("content-length")
        if length is not None:
            try:
                n = int(length)
            except ValueError:
                raise BadRequest("Bad Content-Length")
            if n < 0:
                raise BadRequest("Bad Content-Length")
            if n > MAX_BODY:
                raise BadRequest("Body too large", status=413)
            if n:
                body = rfile.read(n)
                if body is None or len(body) != n:
                    raise BadRequest("Incomplete body")

    return HTTPRequest(
        method=method.upper(),
        path=path,
        query_string=query_string,
        version=version,
        headers=headers,
        body=body,
        remote_addr=remote_addr,
    )
