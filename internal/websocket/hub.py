import threading
import time

from internal.websocket import bot as botmod

ROOMS = ("general", "random", "help")
HISTORY_LIMIT = 50
MAX_TEXT = 500
HEARTBEAT_INTERVAL = 15.0
PONG_TIMEOUT = 60.0


class Hub:
    def __init__(self, logger=None, msg_limiter=None):
        self.lock = threading.RLock()
        self.clients = set()
        self.rooms = {room: set() for room in ROOMS}
        self.history = {room: [] for room in ROOMS}
        self.dm_history = {}
        self.logger = logger
        self.msg_limiter = msg_limiter
        self._hb_thread = None

    def start(self):
        self._hb_thread = threading.Thread(target=self._heartbeat, daemon=True, name="ws-heartbeat")
        self._hb_thread.start()

    def _heartbeat(self):
        while True:
            time.sleep(HEARTBEAT_INTERVAL)
            now = time.time()
            dead = []
            with self.lock:
                snapshot = list(self.clients)
            for client in snapshot:
                if now - client.last_pong > PONG_TIMEOUT:
                    dead.append(client)
                    continue
                try:
                    client.send_ping(b"hb")
                except OSError:
                    dead.append(client)
            for client in dead:
                client.alive = False
                client.close()

    def register(self, client):
        with self.lock:
            self.clients.add(client)

    def unregister(self, client):
        with self.lock:
            self.clients.discard(client)
            room = client.room
            username = client.username
            if room and room in self.rooms:
                self.rooms[room].discard(client)
        if room and username:
            self._broadcast(room, {"type": "system", "text": "%s left the chat." % username, "time": time.time()})
            self._broadcast(room, {"type": "users", "room": room, "users": self.online_users(room)})
            if self.logger:
                self.logger.log_event("ws disconnect user=%s room=%s" % (username, room))

    def handle_message(self, client, msg):
        mtype = msg.get("type")
        if mtype == "join":
            self._handle_join(client, msg)
        elif mtype == "message":
            self._handle_chat_message(client, msg)
        elif mtype == "typing":
            self._handle_typing(client, msg)
        elif mtype == "dm":
            self._handle_dm(client, msg)
        elif mtype == "history":
            self._send_history(client, msg.get("room") or client.room)
        elif mtype == "users":
            room = msg.get("room") or client.room
            if room in self.rooms:
                client.send_json({"type": "users", "room": room, "users": self.online_users(room)})
        elif mtype == "ping":
            client.send_json({"type": "pong", "time": time.time()})

    def _handle_join(self, client, msg):
        username = str(msg.get("username", "")).strip()
        room = str(msg.get("room", "general")).strip()
        if not (1 <= len(username) <= 20) or not all(c.isalnum() or c in "_-" for c in username):
            client.send_json({"type": "error", "text": "Invalid username. Use 1-20 letters, digits, _ or -."})
            return
        if room not in self.rooms:
            client.send_json({"type": "error", "text": "Unknown room. Choose: %s" % ", ".join(ROOMS)})
            return
        old_room = client.room
        old_username = client.username
        with self.lock:
            if any(c.username == username and c is not client for c in self.clients):
                client.send_json({"type": "error", "text": "Username already taken. Pick another one."})
                return
            if old_room and old_room in self.rooms:
                self.rooms[old_room].discard(client)
            client.username = username
            client.room = room
            self.rooms[room].add(client)
        if old_room and old_room != room and old_username:
            self._broadcast(old_room, {"type": "system", "text": "%s left the room." % old_username, "time": time.time()})
            self._broadcast(old_room, {"type": "users", "room": old_room, "users": self.online_users(old_room)})
        if self.logger:
            self.logger.log_event("ws join user=%s room=%s" % (username, room))
        client.send_json({"type": "welcome", "username": username, "room": room, "rooms": list(ROOMS)})
        self._send_history(client, room)
        self._broadcast(room, {"type": "system", "text": "%s joined the room." % username, "time": time.time()})
        self._broadcast(room, {"type": "users", "room": room, "users": self.online_users(room)})

    def _handle_chat_message(self, client, msg):
        if not client.username or not client.room:
            client.send_json({"type": "error", "text": "Join a room first."})
            return
        text = str(msg.get("text", "")).strip()[:MAX_TEXT]
        if not text:
            return
        if self.msg_limiter is not None and not self.msg_limiter.allow("msg:" + client.username):
            client.send_json({"type": "error", "text": "You are sending messages too fast. Please slow down."})
            return
        payload = {
            "type": "message",
            "from": client.username,
            "room": client.room,
            "text": text,
            "time": time.time(),
        }
        self._broadcast(client.room, payload)
        self._record(client.room, payload)
        if botmod.should_reply(text):
            self._bot_speak(client.room, text, client.username)

    def _handle_typing(self, client, msg):
        if not client.username or not client.room:
            return
        self._broadcast(
            client.room,
            {"type": "typing", "username": client.username, "room": client.room},
            exclude=client,
        )

    def _handle_dm(self, client, msg):
        if not client.username:
            client.send_json({"type": "error", "text": "Join a room first."})
            return
        target = str(msg.get("to", "")).strip()
        text = str(msg.get("text", "")).strip()[:MAX_TEXT]
        if not target or not text:
            return
        if self.msg_limiter is not None and not self.msg_limiter.allow("msg:" + client.username):
            client.send_json({"type": "error", "text": "You are sending messages too fast. Please slow down."})
            return
        payload = {"type": "dm", "from": client.username, "to": target, "text": text, "time": time.time()}
        if target.lower() == "bot":
            client.send_json(payload)
            key = tuple(sorted((client.username, "Bot")))
            self._record_dm(key, payload)
            self._bot_dm(client, text)
            return
        with self.lock:
            peer = next((c for c in self.clients if c.username == target), None)
        if peer is None:
            client.send_json({"type": "error", "text": "User '%s' is not online." % target})
            return
        client.send_json(payload)
        peer.send_json(payload)
        key = tuple(sorted((client.username, target)))
        self._record_dm(key, payload)

    def _bot_speak(self, room, text, username):
        answer = botmod.reply(text, username)
        payload = {"type": "message", "from": "Bot", "room": room, "text": answer, "time": time.time(), "bot": True}
        self._broadcast(room, payload)
        self._record(room, payload)

    def _bot_dm(self, client, text):
        answer = botmod.reply(text, client.username or "friend")
        payload = {"type": "dm", "from": "Bot", "to": client.username, "text": answer, "time": time.time(), "bot": True}
        client.send_json(payload)
        key = tuple(sorted((client.username, "Bot")))
        self._record_dm(key, payload)

    def _send_history(self, client, room):
        if room not in self.history:
            room = "general"
        with self.lock:
            messages = list(self.history[room])
        client.send_json({"type": "history", "room": room, "messages": messages})

    def _record(self, room, payload):
        with self.lock:
            self.history[room].append(payload)
            if len(self.history[room]) > HISTORY_LIMIT:
                self.history[room] = self.history[room][-HISTORY_LIMIT:]

    def _record_dm(self, key, payload):
        with self.lock:
            self.dm_history.setdefault(key, []).append(payload)
            if len(self.dm_history[key]) > HISTORY_LIMIT:
                self.dm_history[key] = self.dm_history[key][-HISTORY_LIMIT:]

    def dm_history_for(self, user_a, user_b):
        with self.lock:
            return list(self.dm_history.get(tuple(sorted((user_a, user_b))), []))

    def online_users(self, room):
        with self.lock:
            users = sorted(c.username for c in self.rooms.get(room, set()) if c.username)
        return users

    def _broadcast(self, room, payload, exclude=None):
        with self.lock:
            targets = list(self.rooms.get(room, set()))
        for client in targets:
            if client is exclude:
                continue
            try:
                client.send_json(payload)
            except OSError:
                client.alive = False
                client.close()
