
import os
import sys
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
PORT = 18080


class HTTPIntegrationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.process = None

        env = os.environ.copy()
        env.update({
            "HOST": HOST,
            "PORT": str(PORT),
            "BACKEND_HOST": HOST,
            "BACKEND_PORTS": "18081,18082,18083",
            "HEALTH_CHECK_INTERVAL": "2",
            "DATABASE_PATH": str(
                Path(cls.temp_dir.name) / "integration.db"
            ),
            "LOG_FILE": str(
                Path(cls.temp_dir.name) / "integration.log"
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
                raise RuntimeError("Integration server stopped")

            try:
                with socket.create_connection(
                    (HOST, PORT), timeout=1
                ):
                    break
            except OSError:
                time.sleep(0.25)
        else:
            cls.stop_server()
            raise RuntimeError("Integration server did not start")

    @classmethod
    def stop_server(cls):
        if cls.process and cls.process.poll() is None:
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

    def request(self, method, path, body=""):
        body_bytes = body.encode("utf-8")

        request = (
            f"{method} {path} HTTP/1.1\r\n"
            f"Host: {HOST}:{PORT}\r\n"
            "Connection: close\r\n"
            "Content-Type: application/json\r\n"
            f"Content-Length: {len(body_bytes)}\r\n"
            "\r\n"
        ).encode("ascii") + body_bytes

        with socket.create_connection(
            (HOST, PORT), timeout=5
        ) as sock:
            sock.settimeout(5)
            sock.sendall(request)

            response = b""

            while True:
                try:
                    chunk = sock.recv(4096)
                except socket.timeout:
                    break

                if not chunk:
                    break

                response += chunk

        headers, _, response_body = response.partition(
            b"\r\n\r\n"
        )

        status_line = headers.split(b"\r\n", 1)[0]
        status = int(status_line.split()[1])

        return status, response_body

    def test_health_endpoint(self):
        status, body = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertIn(b"healthy", body)

    def test_home_page(self):
        status, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertTrue(body)

    def test_application_statistics(self):
        status, body = self.request("GET", "/api/stats")
        self.assertEqual(status, 200)
        self.assertIn(b"websocket", body)

    def test_log_statistics(self):
        status, body = self.request("GET", "/api/logs/stats")
        self.assertEqual(status, 200)
        self.assertIn(b"stored_entries", body)

    def test_log_search(self):
        status, body = self.request(
            "GET", "/api/logs?level=INFO&limit=10"
        )
        self.assertEqual(status, 200)
        self.assertIn(b"logs", body)

    def test_playground_post(self):
        status, body = self.request(
            "POST",
            "/api/playground",
            '{"message":"integration test"}'
        )
        self.assertEqual(status, 200)
        self.assertIn(b"integration test", body)

    def test_unknown_route(self):
        status, body = self.request(
            "GET", "/this-route-does-not-exist"
        )
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
