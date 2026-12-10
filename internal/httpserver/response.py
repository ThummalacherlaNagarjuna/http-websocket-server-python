import html
from email.utils import formatdate

REASONS = {
    200: "OK",
    204: "No Content",
    302: "Found",
    303: "See Other",
    400: "Bad Request",
    404: "Not Found",
    405: "Method Not Allowed",
    413: "Payload Too Large",
    429: "Too Many Requests",
    500: "Internal Server Error",
}

SERVER_NAME = "PythonHTTP-From-Scratch/1.0"


class Response:
    def __init__(self, status=200, body=b"", content_type="text/html; charset=utf-8", headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.status = status
        self.body = body
        self.headers = {"Content-Type": content_type}
        if headers:
            self.headers.update(headers)

    def build(self, version="HTTP/1.1", keep_alive=True):
        reason = REASONS.get(self.status, "Unknown")
        lines = ["%s %d %s" % (version, self.status, reason)]
        hdrs = dict(self.headers)
        hdrs["Content-Length"] = str(len(self.body))
        hdrs["Connection"] = "keep-alive" if keep_alive else "close"
        hdrs.setdefault("Date", formatdate(usegmt=True))
        hdrs.setdefault("Server", SERVER_NAME)
        if keep_alive:
            hdrs.setdefault("Keep-Alive", "timeout=30, max=100")
        for name, value in hdrs.items():
            lines.append("%s: %s" % (name, value))
        head = "\r\n".join(lines) + "\r\n\r\n"
        return head.encode("latin-1") + self.body

    @classmethod
    def html(cls, body, status=200, headers=None):
        return cls(status, body, "text/html; charset=utf-8", headers)

    @classmethod
    def text(cls, body, status=200):
        return cls(status, body, "text/plain; charset=utf-8")

    @classmethod
    def redirect(cls, location, status=303):
        return cls(status, b"", headers={"Location": location})

    @classmethod
    def error(cls, status, message):
        reason = REASONS.get(status, "Error")
        page = (
            "<!DOCTYPE html>\n<html>\n<head><meta charset=\"utf-8\">"
            "<title>%d %s</title>\n<style>\n"
            "body{font-family:Arial,sans-serif;background:#0f172a;color:#e2e8f0;"
            "display:flex;align-items:center;justify-content:center;height:100vh;margin:0}\n"
            ".box{text-align:center}\nh1{font-size:64px;margin:0;color:#38bdf8}\n"
            "p{color:#94a3b8}a{color:#38bdf8}\n"
            "</style>\n</head>\n<body>\n<div class=\"box\">\n"
            "<h1>%d</h1>\n<p>%s</p>\n<p><a href=\"/\">Back to Home</a></p>\n"
            "</div>\n</body>\n</html>\n"
        ) % (status, reason, status, html.escape(message))
        return cls(status, page)
