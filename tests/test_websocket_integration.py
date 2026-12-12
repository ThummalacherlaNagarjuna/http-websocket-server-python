
import os
import sys
import json
import socket
import struct
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
PORT = 18180


class WebSocketClient:

    def __init__(self, username):
        self.sock = socket.create_connection(
            (HOST, PORT), timeout=5
        )
        self.sock.settimeout(5)
        self.buffer = b""
        self.username = username

        self.handshake()

    def receive_until(self, marker):
        while marker not in self.buffer:
            data = self.sock.recv(4096)

            if not data:
                raise ConnectionError("Server disconnected")

            self.buffer += data

        result, self.buffer = self.buffer.split(
            marker, 1
        )

        return result

    def handshake(self):
        request = (
            "GET /ws HTTP/1.1\r\n"
            f"Host: {HOST}:{PORT}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
            "\r\n"
        )

        self.sock.sendall(request.encode("ascii"))

        response = self.receive_until(b"\r\n\r\n")
        status = response.split(b"\r\n", 1)[0]

        if b"101" not in status:
            raise AssertionError(
                f"WebSocket handshake failed: {status!r}"
            )

    def send_json(self, data):
        payload = json.dumps(data).encode("utf-8")
        mask = os.urandom(4)

        length = len(payload)

        if length < 126:
            header = bytes([0x81, 0x80 | length])

        elif length < 65536:
            header = (
                bytes([0x81, 0x80 | 126])
                + struct.pack("!H", length)
            )

        else:
            header = (
                bytes([0x81, 0x80 | 127])
                + struct.pack("!Q", length)
            )

        masked = bytes(
            byte ^ mask[index % 4]
            for index, byte in enumerate(payload)
        )

        self.sock.sendall(header + mask + masked)

    def receive_frame(self):
        def read_exact(size):
            while len(self.buffer) < size:
                data = self.sock.recv(4096)

                if not data:
                    raise ConnectionError(
                        "WebSocket connection closed"
                    )

                self.buffer += data

            result = self.buffer[:size]
            self.buffer = self.buffer[size:]

            return result

        first, second = read_exact(2)

        opcode = first & 0x0F
        length = second & 0x7F

        if length == 126:
            length = struct.unpack(
                "!H", read_exact(2)
            )[0]

        elif length == 127:
            length = struct.unpack(
                "!Q", read_exact(8)
            )[0]

        payload = read_exact(length)

        if opcode == 8:
            raise ConnectionError("WebSocket closed")

        if opcode == 9:
            return None

        if opcode != 1:
            return None

        return json.loads(payload.decode("utf-8"))

    def wait_for(self, message_type, text=None):
        deadline = time.time() + 8

        while time.time() < deadline:
            event = self.receive_frame()

            if not event:
                continue

            if event.get("type") != message_type:
                continue

            if text is not None and event.get("text") != text:
                continue

            return event

        raise AssertionError(
            f"Did not receive expected event: {message_type}"
        )

    def join(self, room="general"):
        self.send_json({
            "type": "join",
            "username": self.username,
            "room": room
        })

        return self.wait_for("welcome")

    def close(self):
        try:
            self.sock.sendall(b"\x88\x80" + os.urandom(4))
        except OSError:
            pass

        try:
            self.sock.close()
        except OSError:
            pass


class WebSocketIntegrationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.process = None

        env = os.environ.copy()

        env.update({
            "HOST": HOST,
            "PORT": str(PORT),
            "BACKEND_HOST": HOST,
            "BACKEND_PORTS": "18181,18182,18183",
            "HEALTH_CHECK_INTERVAL": "2",
            "DATABASE_PATH": str(
                Path(cls.temp_dir.name) / "websocket.db"
            ),
            "LOG_FILE": str(
                Path(cls.temp_dir.name) / "websocket.log"
            )
        })

        cls.process = subprocess.Popen(
            [sys.executable, "main.py"],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        deadline = time.time() + 20

        while time.time() < deadline:
            if cls.process.poll() is not None:
                raise RuntimeError(
                    "WebSocket test server stopped"
                )

            try:
                with socket.create_connection(
                    (HOST, PORT), timeout=1
                ):
                    break
            except OSError:
                time.sleep(0.25)

        else:
            cls.stop_server()
            raise RuntimeError(
                "WebSocket test server did not start"
            )

    @classmethod
    def stop_server(cls):
        if cls.process is not None:
            if cls.process.poll() is None:
                cls.process.terminate()

                try:
                    cls.process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    cls.process.kill()
                    cls.process.wait(timeout=5)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.stop_server()
        finally:
            cls.temp_dir.cleanup()

    def tearDown(self):
        for client in getattr(self, "clients", []):
            client.close()

    def setUp(self):
        self.clients = []

    def create_client(self, username):
        client = WebSocketClient(username)
        self.clients.append(client)
        return client

    def test_websocket_handshake(self):
        client = self.create_client("HandshakeUser")

        self.assertIsNotNone(client.sock)

    def test_client_can_join_room(self):
        client = self.create_client("JoinUser")

        welcome = client.join("general")

        self.assertEqual(welcome["type"], "welcome")
        self.assertEqual(welcome["username"], "JoinUser")
        self.assertEqual(welcome["room"], "general")

    def test_room_message_broadcast(self):
        first = self.create_client("Sender")
        second = self.create_client("Receiver")

        first.join("general")
        second.join("general")

        first.send_json({
            "type": "message",
            "text": "integration test message"
        })

        received = second.wait_for(
            "message",
            "integration test message"
        )

        self.assertEqual(received["from"], "Sender")
        self.assertEqual(received["room"], "general")

    def test_multiple_clients_connect(self):
        first = self.create_client("ClientOne")
        second = self.create_client("ClientTwo")

        first.join("random")
        second.join("random")

        self.assertEqual(first.username, "ClientOne")
        self.assertEqual(second.username, "ClientTwo")


if __name__ == "__main__":
    unittest.main()
