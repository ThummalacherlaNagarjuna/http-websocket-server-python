import base64
import hashlib

from internal.httpserver.response import Response
from internal.websocket.client import WSClient

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def compute_accept_key(sec_websocket_key):
    digest = hashlib.sha1((sec_websocket_key + WS_GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


class WebSocketHandler:
    def __init__(self, hub):
        self.hub = hub

    def wants_upgrade(self, request):
        if request.path != "/ws":
            return False
        upgrade = request.header("upgrade", "").lower()
        connection = request.header("connection", "").lower()
        return "websocket" in upgrade and "upgrade" in connection

    def handle(self, request, conn, rfile):
        key = request.header("sec-websocket-key")
        version = (request.header("sec-websocket-version", "") or "").strip()
        if not key or version != "13":
            resp = Response.error(400, "Bad WebSocket handshake: missing key or unsupported version")
            try:
                conn.sendall(resp.build(keep_alive=False))
            except OSError:
                pass
            return

        accept = compute_accept_key(key.strip())
        handshake = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Accept: %s\r\n"
            "\r\n" % accept
        )
        conn.sendall(handshake.encode("ascii"))

        client = WSClient(conn, rfile, request.remote_addr)
        self.hub.register(client)
        try:
            client.run(self.hub)
        finally:
            self.hub.unregister(client)
            client.close()
