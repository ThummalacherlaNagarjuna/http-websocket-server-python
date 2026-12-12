
import base64
import hashlib
import json
import socket
import struct
import threading
import time

from collections import defaultdict, deque


ROOMS = ("general", "random", "help")
MAX_MESSAGE = 2000
GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def accept_key(key):
    return base64.b64encode(
        hashlib.sha1((key + GUID).encode()).digest()
    ).decode()


class WSConnection:

    def __init__(self, sock, hub, address):
        self.sock = sock
        self.hub = hub
        self.address = address

        self.username = None
        self.room = None

        self.send_lock = threading.Lock()
        self.alive = True

    def read_exact(self, n):
        data = b""

        while len(data) < n:
            part = self.sock.recv(n - len(data))

            if not part:
                raise ConnectionError("socket closed")

            data += part

        return data

    def frame(self):
        first, second = self.read_exact(2)

        fin = bool(first & 0x80)
        opcode = first & 0x0f

        if first & 0x70 or not second & 0x80:
            raise ValueError("invalid client frame")

        length = second & 0x7f

        if length == 126:
            length = struct.unpack(
                "!H",
                self.read_exact(2)
            )[0]

        elif length == 127:
            length = struct.unpack(
                "!Q",
                self.read_exact(8)
            )[0]

        if length > MAX_MESSAGE + 1024:
            raise ValueError("frame too large")

        mask = self.read_exact(4)
        payload = self.read_exact(length)

        payload = bytes(
            b ^ mask[i % 4]
            for i, b in enumerate(payload)
        )

        return fin, opcode, payload

    def send_frame(self, payload, opcode=1):
        if not self.alive:
            return

        n = len(payload)

        head = bytes([0x80 | opcode])

        if n < 126:
            head += bytes([n])

        elif n < 65536:
            head += bytes([126]) + struct.pack("!H", n)

        else:
            head += bytes([127]) + struct.pack("!Q", n)

        with self.send_lock:
            if self.alive:
                self.sock.sendall(head + payload)

    def send(self, obj):
        self.send_frame(
            json.dumps(
                obj,
                ensure_ascii=False
            ).encode("utf-8")
        )

    def close(self):
        self.alive = False

        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

        try:
            self.sock.close()
        except OSError:
            pass

    def run(self):
        try:
            while self.alive:
                fin, opcode, payload = self.frame()

                if opcode == 8:
                    break

                if opcode == 9:
                    self.send_frame(payload, 10)
                    continue

                if opcode != 1 or not fin:
                    raise ValueError(
                        "only complete text frames are supported"
                    )

                message = json.loads(
                    payload.decode("utf-8")
                )

                self.hub.handle(self, message)

        except (OSError, ConnectionError):
            pass

        except (ValueError, UnicodeError, json.JSONDecodeError) as exc:
            self.hub.log_event(
                30,
                "websocket_protocol_error",
                "WebSocket protocol error",
                {
                    "client": str(self.address),
                    "reason": str(exc)
                }
            )

        except Exception:
            self.hub.logger.exception(
                "WebSocket client processing failed",
                extra={
                    "event": "websocket_client_error",
                    "details": {
                        "client": str(self.address)
                    }
                }
            )

        finally:
            self.hub.unregister(self)
            self.close()


class ChatHub:

    def __init__(self, database, logger):
        self.db = database
        self.logger = logger

        self.lock = threading.RLock()

        self.clients = set()

        self.rooms = {
            room: set()
            for room in ROOMS
        }

        self.history = defaultdict(
            lambda: deque(maxlen=100)
        )

        self.started = time.time()

        self.total_messages = 0
        self.total_dms = 0
        self.total_connections = 0

        self.running = True

    # -----------------------------------------
    # STRUCTURED LOGGING
    # -----------------------------------------

    def log_event(
        self,
        level,
        event,
        message,
        details=None
    ):
        self.logger.log(
            level,
            message,
            extra={
                "event": event,
                "details": details or {}
            }
        )

    # -----------------------------------------
    # CONNECTION MANAGEMENT
    # -----------------------------------------

    def register(self, client):
        with self.lock:
            self.clients.add(client)
            self.total_connections += 1

        self.log_event(
            20,
            "chat_connected",
            "WebSocket client registered",
            {
                "client": str(client.address)
            }
        )

    def unregister(self, client):
        with self.lock:
            self.clients.discard(client)

            room = client.room
            name = client.username

            if room in self.rooms:
                self.rooms[room].discard(client)

        if name:
            self.broadcast(
                room,
                {
                    "type": "system",
                    "text": f"{name} disconnected"
                }
            )

            self.broadcast_users(room)

        self.log_event(
            20,
            "chat_disconnected",
            "Chat client disconnected",
            {
                "username": name,
                "room": room,
                "client": str(client.address)
            }
        )

    # -----------------------------------------
    # MESSAGE HANDLING
    # -----------------------------------------

    def handle(self, client, data):
        if not isinstance(data, dict):
            return

        kind = data.get("type")

        if kind == "join":
            self.join(client, data)

        elif kind == "message":
            self.message(client, data)

        elif kind == "typing":
            self.broadcast(
                client.room,
                {
                    "type": "typing",
                    "username": client.username
                },
                exclude=client
            )

        elif kind == "dm":
            self.dm(client, data)

        elif kind == "dm_history":
            peer = str(
                data.get("username", "")
            )[:20]

            client.send({
                "type": "dm_history",
                "messages": self.db.dm_history(
                    client.username or "",
                    peer
                )
            })

        elif kind == "ping":
            client.send({
                "type": "pong",
                "time": time.time()
            })

    # -----------------------------------------
    # JOIN ROOM
    # -----------------------------------------

    def join(self, client, data):
        name = str(
            data.get("username", "")
        ).strip()

        room = str(
            data.get("room", "general")
        )

        if (
            not name
            or len(name) > 20
            or not all(
                c.isalnum() or c in "_-"
                for c in name
            )
        ):
            client.send({
                "type": "error",
                "text": "Username must be 1-20 letters, numbers, _ or -"
            })

            self.log_event(
                30,
                "chat_invalid_username",
                "Invalid chat username rejected"
            )

            return

        if room not in ROOMS:
            room = "general"

        with self.lock:
            if any(
                c is not client
                and c.username
                and c.username.lower() == name.lower()
                for c in self.clients
            ):
                client.send({
                    "type": "error",
                    "text": "Username is already in use"
                })

                self.log_event(
                    30,
                    "chat_duplicate_username",
                    "Duplicate username rejected",
                    {"username": name}
                )

                return

            old = client.room

            if old in self.rooms:
                self.rooms[old].discard(client)

            client.username = name
            client.room = room

            self.rooms[room].add(client)

        self.db.register_user(name)
        self.db.ensure_room(room)

        if old:
            self.broadcast(
                old,
                {
                    "type": "system",
                    "text": f"{name} left the room"
                }
            )

        client.send({
            "type": "welcome",
            "username": name,
            "room": room
        })

        history = self.db.room_history(room)

        client.send({
            "type": "history",
            "messages": history
        })

        self.broadcast(
            room,
            {
                "type": "system",
                "text": f"{name} joined the room"
            },
            exclude=client
        )

        self.broadcast_users(room)

        self.log_event(
            20,
            "chat_user_joined",
            "User joined chat room",
            {
                "username": name,
                "room": room
            }
        )

    # -----------------------------------------
    # ROOM MESSAGES
    # -----------------------------------------

    def message(self, client, data):
        if not client.username or not client.room:
            return

        text = str(
            data.get("text", "")
        ).strip()

        if not text or len(text) > MAX_MESSAGE:
            client.send({
                "type": "error",
                "text": f"Message must be 1-{MAX_MESSAGE} characters"
            })
            return

        self.db.save(
            client.room,
            client.username,
            text
        )

        self.total_messages += 1

        event = {
            "type": "message",
            "from": client.username,
            "room": client.room,
            "text": text,
            "time": time.time()
        }

        self.broadcast(
            client.room,
            event
        )

        self.history[client.room].append(event)

        self.log_event(
            20,
            "chat_message",
            "Chat message sent",
            {
                "username": client.username,
                "room": client.room
            }
        )

    # -----------------------------------------
    # DIRECT MESSAGES
    # -----------------------------------------

    def dm(self, client, data):
        if not client.username:
            return

        peer = str(
            data.get("to", "")
        ).strip()[:20]

        text = str(
            data.get("text", "")
        ).strip()

        if not peer or not text or len(text) > MAX_MESSAGE:
            return

        with self.lock:
            target = next(
                (
                    c for c in self.clients
                    if c.username
                    and c.username.lower() == peer.lower()
                ),
                None
            )

        if target is None:
            client.send({
                "type": "error",
                "text": "User is not online"
            })
            return

        self.db.save(
            "direct",
            client.username,
            text,
            target.username,
            "dm"
        )

        event = {
            "type": "dm",
            "from": client.username,
            "to": target.username,
            "text": text,
            "time": time.time()
        }

        client.send(event)

        if target is not client:
            target.send(event)

        self.total_dms += 1

        self.log_event(
            20,
            "chat_dm",
            "Direct message sent",
            {
                "sender": client.username,
                "receiver": target.username
            }
        )

    # -----------------------------------------
    # BROADCAST
    # -----------------------------------------

    def broadcast(self, room, event, exclude=None):
        if room not in self.rooms:
            return

        with self.lock:
            targets = list(self.rooms[room])

        for client in targets:
            if client is not exclude:
                try:
                    client.send(event)
                except OSError:
                    client.close()

    # -----------------------------------------
    # USER LIST
    # -----------------------------------------

    def broadcast_users(self, room):
        if room not in self.rooms:
            return

        with self.lock:
            users = sorted(
                c.username
                for c in self.rooms[room]
                if c.username
            )

            targets = list(self.rooms[room])

        for client in targets:
            try:
                client.send({
                    "type": "users",
                    "users": users
                })

            except OSError:
                client.close()

    # -----------------------------------------
    # STATISTICS
    # -----------------------------------------

    def stats(self):
        with self.lock:
            return {
                "active_connections": len(self.clients),

                "room_counts": {
                    room: len(clients)
                    for room, clients in self.rooms.items()
                },

                "total_connections": self.total_connections,
                "total_messages": self.total_messages,
                "total_dms": self.total_dms,

                "uptime_seconds": round(
                    time.time() - self.started,
                    2
                )
            }

    # -----------------------------------------
    # SHUTDOWN
    # -----------------------------------------

    def stop(self):
        self.running = False

        with self.lock:
            clients = list(self.clients)

        for client in clients:
            client.close()

        self.log_event(
            20,
            "chat_hub_stopped",
            "Chat hub stopped"
        )
