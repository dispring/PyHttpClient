import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


class ServerHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/hello?name=cli":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"hello, cli\n")
        else:
            self.send_error(404)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        header = self.headers.get("X-Test", "").encode("ascii")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(header + b"\n" + body)

    def do_PUT(self):
        self.send_response(204)
        self.end_headers()

    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="module")
def server_url():
    with ThreadingHTTPServer(("127.0.0.1", 0), ServerHandler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()


def run_client(*args):
    return subprocess.run(
        [sys.executable, "-m", "pyhttpclient", *args],
        capture_output=True,
        timeout=10,
    )


def test_get_prints_response_body(server_url):
    result = run_client(f"{server_url}/hello?name=cli")

    assert result.returncode == 0, result.stderr
    assert result.stdout == b"hello, cli\n"
    assert result.stderr == b""


def test_reports_invalid_url():
    result = run_client("bad-url")

    assert result.returncode == 1, result.stderr
    assert result.stdout == b""
    assert b"bad-url" in result.stderr
    assert b"Traceback" not in result.stderr


def test_reports_http_error(server_url):
    result = run_client(f"{server_url}/missing")

    assert result.returncode == 1, result.stderr
    assert b"404" in result.stderr
    assert b"Traceback" not in result.stderr


def test_post_sends_utf8_body_and_headers(server_url):
    result = run_client(
        server_url, "-X", "post", "-d", "привет",
        "-H", "X-Test: first", "-H", "x-test: second", "-H", "X-Test: one:two",
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == "one:two\nпривет".encode("utf-8")


def test_accepts_put(server_url):
    result = run_client(server_url, "--method", "PUT")

    assert result.returncode == 0, result.stderr
    assert result.stdout == b""


@pytest.mark.parametrize(
    ("option", "value", "message"),
    [
        ("--method", "bad method", b"invalid HTTP method"),
        ("--header", "missing-colon", b"expected a header"),
        ("--header", "invalid name: value", b"expected a header"),
        ("--header", "X-Test: first\r\nsecond", b"invalid HTTP header value"),
    ],
)
def test_rejects_malformed_request_options(option, value, message):
    result = run_client("bad-url", option, value)

    assert result.returncode == 2, result.stderr
    assert message in result.stderr
