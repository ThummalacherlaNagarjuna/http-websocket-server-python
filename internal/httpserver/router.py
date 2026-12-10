import html
import mimetypes
import os
import traceback

from internal.httpserver.handler import HTTPRequest
from internal.httpserver.response import Response

CHARSET_TYPES = ("text/", "application/javascript", "application/json")


def guess_content_type(path):
    ctype, _ = mimetypes.guess_type(path)
    if ctype is None:
        ctype = "application/octet-stream"
    if any(ctype.startswith(t) or ctype == t for t in CHARSET_TYPES) and "charset" not in ctype:
        ctype += "; charset=utf-8"
    return ctype


class Router:
    def __init__(self):
        self.routes = {}
        self.static_root = None

    def add(self, method, path, handler):
        self.routes[(method.upper(), path)] = handler

    def serve_static(self, root):
        self.static_root = os.path.realpath(root)

    def dispatch(self, request):
        handler = self.routes.get((request.method, request.path))
        if handler is not None:
            try:
                return handler(request)
            except Exception:
                traceback.print_exc()
                return Response.error(500, "Internal Server Error")
        if any(p == request.path for (_m, p) in self.routes):
            return Response.error(405, "Method Not Allowed for this path")
        resp = self._try_static(request.path)
        if resp is not None:
            return resp
        return Response.error(404, "Not Found: " + request.path)

    def _try_static(self, path):
        if self.static_root is None:
            return None
        rel = path.lstrip("/")
        if rel == "":
            rel = "index.html"
        full = os.path.realpath(os.path.join(self.static_root, rel))
        if full != self.static_root and not full.startswith(self.static_root + os.sep):
            return None
        if os.path.isdir(full):
            full = os.path.join(full, "index.html")
        if not os.path.isfile(full):
            return None
        with open(full, "rb") as f:
            data = f.read()
        return Response(200, data, guess_content_type(full))


def handle_submit(request):
    data = request.form
    name = html.escape(data.get("name", [""])[0][:100])
    message = html.escape(data.get("message", [""])[0][:1000])
    page = (
        "<!DOCTYPE html>\n<html>\n<head><meta charset=\"utf-8\">"
        "<title>Form Submitted</title>\n<style>\n"
        "body{font-family:Arial,sans-serif;background:#0f172a;color:#e2e8f0;"
        "display:flex;align-items:center;justify-content:center;height:100vh;margin:0}\n"
        ".box{background:#1e293b;padding:32px 40px;border-radius:12px;text-align:center}\n"
        "a{color:#38bdf8}\n</style>\n</head>\n<body>\n<div class=\"box\">\n"
        "<h1>Form Submitted</h1>\n<p><strong>Name:</strong> %s</p>\n"
        "<p><strong>Message:</strong> %s</p>\n"
        "<p><a href=\"/\">Back to Home</a></p>\n</div>\n</body>\n</html>\n"
    ) % (name or "(empty)", message or "(empty)")
    return Response.html(page)


def create_router(static_dir):
    router = Router()
    router.serve_static(static_dir)

    def static_page(filename):
        full = os.path.join(static_dir, filename)

        def handler(request):
            with open(full, "rb") as f:
                data = f.read()
            return Response(200, data, "text/html; charset=utf-8")

        return handler

    router.add("GET", "/", static_page("index.html"))
    router.add("GET", "/index.html", static_page("index.html"))
    router.add("GET", "/about", static_page("about.html"))
    router.add("GET", "/about.html", static_page("about.html"))
    router.add("GET", "/chat", static_page("chat.html"))
    router.add("GET", "/chat.html", static_page("chat.html"))
    router.add("POST", "/submit", handle_submit)
    return router
