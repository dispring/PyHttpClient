import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class TestServerHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/hello?name=cli":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"hello, cli\n")
        else:
            self.send_error(404)

    def log_message(self, format, *args):
        pass


class ClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), TestServerHandler)
        cls.addClassCleanup(server.server_close)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        cls.addClassCleanup(worker.join)
        cls.addClassCleanup(server.shutdown)
        cls.url = f"http://127.0.0.1:{server.server_port}"

    def run_client(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "pyhttpclient", *args],
            capture_output=True,
            timeout=10,
        )

    def test_get_prints_response_body(self):
        result = self.run_client(f"{self.url}/hello?name=cli")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"hello, cli\n")
        self.assertEqual(result.stderr, b"")

    def test_reports_invalid_url(self):
        result = self.run_client("bad-url")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"bad-url", result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)

    def test_reports_http_error(self):
        result = self.run_client(f"{self.url}/missing")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(b"404", result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
