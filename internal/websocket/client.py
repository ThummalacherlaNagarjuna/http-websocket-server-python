import json
import socket
import struct
import threading
import time

MAX_FRAME = 1 << 20


class ProtocolError(Exception):
    pass


class WSClient:
    def __init__(self, conn, rfile, remote_addr):
        self.conn = conn
        self.rfile = rfile
        self.remote_addr = remote_addr
        self.username = None
        self.room = None
        self.connected_at = time.time()
        self.last_pong = time.time()
        self.alive = True
        self._write_lock = threading.Lock()

    def run(self, hub):
        frag_opcode = None
        frag_buffer = b""
        while self.alive:
            try:
                frame = self.read_frame()
            except (ProtocolError, ConnectionError, OSError, socket.timeout):
                break
            if frame is None:
                break
            opcode, data, fin = frame

            if opcode == 0x8:
                try:
                    self.send_close()
                except OSError:
                    pass
                break
            if opcode == 0x9:
                self.send_pong(data)
                continue
            if opcode == 0xA:
                self.last_pong = time.time()
                continue

            if opcode in (0x1, 0x2):
                if not fin:
                    frag_opcode = opcode
                    frag_buffer = data
                    continue
                payload = data
            elif opcode == 0x0:
                frag_buffer += data
                if not fin:
                    continue
                payload = frag_buffer
                opcode = frag_opcode or 0x1
                frag_buffer = b""
                frag_opcode = None
            else:
                continue

            if opcode != 0x1:
                continue
            try:
                msg = json.loads(payload.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            if isinstance(msg, dict):
                hub.handle_message(self, msg)

    def read_frame(self):
        head = self._read_exact(2)
        if head is None:
            return None
        b1, b2 = head
        fin = bool(b1 & 0x80)
        opcode = b1 & 0x0F
        masked = bool(b2 & 0x80)
        length = b2 & 0x7F
        if length == 126:
            raw = self._read_exact(2)
            if raw is None:
                return None
            length = struct.unpack(">H", raw)[0]
        elif length == 127:
            raw = self._read_exact(8)
            if raw is None:
                return None
            length = struct.unpack(">Q", raw)[0]
        if length > MAX_FRAME:
            raise ProtocolError("frame too large")
        mask = self._read_exact(4) if masked else None
        data = self._read_exact(length) if length else b""
        if data is None:
            return None
        if mask:
            data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        return opcode, data, fin

    def _read_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.rfile.read(n - len(buf))
            if not chunk:
                if buf:
                    raise ConnectionError("truncated frame")
                return None
            buf += chunk
        return buf

    def send_frame(self, opcode, payload=b"", fin=True):
        if isinstance(payload, str):
            payload = payload.encode("utf-8")
        header = bytes([(0x80 if fin else 0) | opcode])
        n = len(payload)
        if n < 126:
            header += bytes([n])
        elif n < 65536:
            header += bytes([126]) + struct.pack(">H", n)
        else:
            header += bytes([127]) + struct.pack(">Q", n)
        with self._write_lock:
            self.conn.sendall(header + payload)

    def send_text(self, text):
        self.send_frame(0x1, text)

    def send_json(self, obj):
        self.send_text(json.dumps(obj, separators=(",", ":")))

    def send_ping(self, payload=b""):
        self.send_frame(0x9, payload)

    def send_pong(self, payload=b""):
        self.send_frame(0xA, payload)

    def send_close(self):
        try:
            self.send_frame(0x8, struct.pack(">H", 1000))
        except OSError:
            pass

    def close(self):
        self.alive = False
        try:
            self.conn.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.conn.close()
        except OSError:
            pass
