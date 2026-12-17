import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from linkfetch import LinkFetch, LinkFetchError

seen = []


class Api(BaseHTTPRequestHandler):
    def reply(self, status, body):
        self.send_response(status)
        self.send_header("x-credits-remaining", "499")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_GET(self):
        url = urlparse(self.path)
        query = parse_qs(url.query)
        seen.append((url.path, query, self.headers["Authorization"]))
        if url.path == "/v1/companies/broke":
            return self.reply(402, {"error": {"code": "out_of_credits", "message": "No credits left"}})
        page = int(query.get("page", ["1"])[0])
        self.reply(200, {"data": [{"id": i} for i in range(50 if page < 3 else 5)]})

    def do_POST(self):
        seen.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"]))), None))
        self.reply(200, {"ok": True})

    def log_message(self, *args):
        pass


class ClientTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Api)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.lf = LinkFetch("lf_test", base_url=f"http://127.0.0.1:{cls.server.server_port}")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        seen.clear()

    def test_filters(self):
        self.lf.search_jobs("data engineer", country=["US", "DE"], salary=True)
        path, query, auth = seen[0]
        self.assertEqual((path, auth), ("/v1/jobs", "Bearer lf_test"))
        self.assertEqual(query["country"], ["US", "DE"])
        self.assertEqual(query["salary"], ["1"])
        self.assertNotIn("company", query)
        self.assertEqual(self.lf.credits_remaining, 499)

    def test_iter_stops(self):
        self.assertEqual(len(list(self.lf.iter_jobs("x"))), 50)
        self.assertEqual(len(list(self.lf.iter_jobs("x", max_pages=9))), 105)
        self.assertEqual(len(seen), 4)

    def test_extract_body(self):
        self.lf.ai_extract([{"type": "job", "id": 1}], {"stack": "Tools named"})
        self.assertEqual(seen[0][1]["fields"], [{"name": "stack", "description": "Tools named"}])

    def test_error(self):
        with self.assertRaises(LinkFetchError) as caught:
            self.lf.get_company("broke")
        self.assertEqual((caught.exception.status, caught.exception.code), (402, "out_of_credits"))


if __name__ == "__main__":
    unittest.main()
