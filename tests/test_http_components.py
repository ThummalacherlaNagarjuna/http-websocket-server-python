import io
import unittest

from internal.httpserver.handler import BadRequest, parse_request
from internal.httpserver.response import Response
from internal.websocket.handler import compute_accept_key


class HTTPParserTests(unittest.TestCase):
    def test_get_request(self):
        raw = b"GET /about?x=1 HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
        request = parse_request(io.BytesIO(raw), "127.0.0.1:1234")
        self.assertEqual(request.method, "GET")
        self.assertEqual(request.path, "/about")
        self.assertEqual(request.query["x"], ["1"])
        self.assertFalse(request.keep_alive())

    def test_post_body(self):
        body = b"name=Sam"
        raw = (b"POST /submit HTTP/1.1\r\nHost: localhost\r\n"
               b"Content-Type: application/x-www-form-urlencoded\r\n"
               b"Content-Length: 8\r\n\r\n" + body)
        request = parse_request(io.BytesIO(raw))
        self.assertEqual(request.form["name"], ["Sam"])

    def test_malformed_request_rejected(self):
        with self.assertRaises(BadRequest):
            parse_request(io.BytesIO(b"NOT A VALID REQUEST\r\n\r\n"))


class HTTPResponseTests(unittest.TestCase):
    def test_response_contains_status_and_length(self):
        wire = Response.text("hello").build(keep_alive=False)
        self.assertIn(b"HTTP/1.1 200 OK", wire)
        self.assertIn(b"Content-Length: 5", wire)
        self.assertTrue(wire.endswith(b"hello"))


class WebSocketHandshakeTests(unittest.TestCase):
    def test_rfc6455_sample_accept_key(self):
        key = "dGhlIHNhbXBsZSBub25jZQ=="
        self.assertEqual(
            compute_accept_key(key),
            "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=",
        )


if __name__ == "__main__":
    unittest.main()
