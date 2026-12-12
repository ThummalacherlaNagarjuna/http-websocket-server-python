
import unittest

from app.security import SecurityManager, validate_request
from app.http import Request


class SecurityTests(unittest.TestCase):

    def make_request(
        self,
        method="GET",
        path="/",
        body=b"",
        headers=None
    ):
        return Request(
            method=method,
            target=path,
            path=path,
            query={},
            version="HTTP/1.1",
            headers=headers or {"host": "localhost"},
            body=body,
            client="127.0.0.1"
        )

    def test_normal_request_allowed(self):
        security = SecurityManager(limit=5)

        allowed, retry, reason = security.check("127.0.0.1")

        self.assertTrue(allowed)

    def test_rate_limit_blocks_excess_requests(self):
        security = SecurityManager(limit=2, window=10)

        self.assertTrue(security.check("127.0.0.1")[0])
        self.assertTrue(security.check("127.0.0.1")[0])

        allowed, retry, reason = security.check("127.0.0.1")

        self.assertFalse(allowed)
        self.assertGreater(retry, 0)

    def test_temporary_ip_block(self):
        security = SecurityManager(
            limit=1,
            window=10,
            violation_limit=2,
            block_seconds=30
        )

        security.check("127.0.0.1")
        security.check("127.0.0.1")
        security.check("127.0.0.1")

        self.assertTrue(security.is_blocked("127.0.0.1"))

    def test_different_ips_are_independent(self):
        security = SecurityManager(limit=1)

        security.check("192.168.1.1")

        self.assertTrue(
            security.check("192.168.1.2")[0]
        )

    def test_valid_get_request(self):
        request = self.make_request()

        valid, status, message = validate_request(request)

        self.assertTrue(valid)
        self.assertEqual(status, 200)

    def test_invalid_http_method(self):
        request = self.make_request(method="TRACE")

        valid, status, message = validate_request(request)

        self.assertFalse(valid)
        self.assertEqual(status, 405)

    def test_long_path_rejected(self):
        request = self.make_request(
            path="/" + "a" * 2048
        )

        valid, status, message = validate_request(request)

        self.assertFalse(valid)
        self.assertEqual(status, 414)

    def test_large_body_rejected(self):
        request = self.make_request(
            method="POST",
            body=b"x" * (1024 * 1024 + 1)
        )

        valid, status, message = validate_request(request)

        self.assertFalse(valid)
        self.assertEqual(status, 413)


if __name__ == "__main__":
    unittest.main()
