import io, unittest
from app.http import read_request, HTTPError, Response

class HTTPTests(unittest.TestCase):
    def test_get_request(self):
        req=read_request(io.BytesIO(b"GET /x?a=1 HTTP/1.1\r\nHost: localhost\r\n\r\n"))
        self.assertEqual(req.path,"/x")
        self.assertEqual(req.query["a"],["1"])
    def test_post_body(self):
        req=read_request(io.BytesIO(b"POST / HTTP/1.1\r\nHost: x\r\nContent-Length: 3\r\n\r\nabc"))
        self.assertEqual(req.body,b"abc")
    def test_http11_requires_host(self):
        with self.assertRaises(HTTPError):
            read_request(io.BytesIO(b"GET / HTTP/1.1\r\n\r\n"))
    def test_response_length_and_head(self):
        wire=Response(200,b"hello").wire(head=True)
        self.assertIn(b"Content-Length: 5",wire)
        self.assertTrue(wire.endswith(b"\r\n\r\n"))
    def test_reject_bad_length(self):
        with self.assertRaises(HTTPError):
            read_request(io.BytesIO(b"POST / HTTP/1.1\r\nHost: x\r\nContent-Length: nope\r\n\r\n"))

if __name__=="__main__": unittest.main()
