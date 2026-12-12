
import json
import tempfile
import unittest
from pathlib import Path

from app.http import Request
from app.router import build_router


class FakeHub:
    def stats(self):
        return {
            "room_counts": {
                "general": 0,
                "random": 0,
                "help": 0
            }
        }


class PlaygroundTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.router = build_router(
            root=self.root,
            hub=FakeHub(),
            logger=None
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_request(self, method, path, body=b""):
        return Request(
            method=method,
            target=path,
            path=path,
            query={},
            version="HTTP/1.1",
            headers={
                "host": "localhost",
                "content-type": "application/json"
            },
            body=body,
            client="127.0.0.1"
        )

    def get_json(self, response):
        return json.loads(response.body.decode("utf-8"))

    def test_post_valid_json(self):
        payload = {
            "message": "Hello NetworkLab",
            "source": "Test"
        }

        request = self.make_request(
            "POST",
            "/api/playground",
            json.dumps(payload).encode()
        )

        response = self.router(request)
        result = self.get_json(response)

        self.assertEqual(response.status, 200)
        self.assertEqual(result["received"], payload)
        self.assertEqual(result["method"], "POST")
        self.assertEqual(result["path"], "/api/playground")

    def test_get_not_allowed_on_playground(self):
        request = self.make_request(
            "GET",
            "/api/playground"
        )

        response = self.router(request)

        self.assertEqual(response.status, 405)

    def test_invalid_json_returns_400(self):
        request = self.make_request(
            "POST",
            "/api/playground",
            b"{invalid json}"
        )

        response = self.router(request)
        result = self.get_json(response)

        self.assertEqual(response.status, 400)
        self.assertIn("error", result)

    def test_json_array_returns_400(self):
        request = self.make_request(
            "POST",
            "/api/playground",
            b'["one", "two"]'
        )

        response = self.router(request)

        self.assertEqual(response.status, 400)

    def test_unknown_endpoint_returns_404(self):
        request = self.make_request(
            "GET",
            "/this-endpoint-does-not-exist"
        )

        response = self.router(request)

        self.assertEqual(response.status, 404)

    def test_response_content_type_is_json(self):
        request = self.make_request(
            "POST",
            "/api/playground",
            b'{"test": true}'
        )

        response = self.router(request)

        self.assertEqual(response.status, 200)
        self.assertIn(
            "application/json",
            response.content_type
        )


if __name__ == "__main__":
    unittest.main()
