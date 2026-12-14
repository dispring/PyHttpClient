import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


class ServerHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/set-cookie":
            self.send_response(204)
            self.send_header("Set-Cookie", "session=abc; Path=/cookies")
            self.end_headers()
            return

        if self.path in {"/cookies", "/outside"}:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(self.headers.get("Cookie", "").encode("ascii"))
            return

        if self.path == "/slow":
            time.sleep(1)
            return

        if self.path == "/binary":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"\x00\xff\r\n")
            return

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


def test_saves_binary_response(server_url, tmp_path):
    output = tmp_path / "response.bin"
    output.write_bytes(b"old content")

    result = run_client(f"{server_url}/binary", "-o", output)

    assert result.returncode == 0, result.stderr
    assert result.stdout == b""
    assert output.read_bytes() == b"\x00\xff\r\n"


def test_reports_unwritable_output(server_url, tmp_path):
    directory = tmp_path / "directory"
    directory.mkdir()

    result = run_client(f"{server_url}/binary", "--output", directory)

    assert result.returncode == 1, result.stderr
    assert result.stdout == b""
    assert b"Error:" in result.stderr
    assert b"Traceback" not in result.stderr
    assert list(tmp_path.iterdir()) == [directory]


def test_timeout_preserves_existing_output(server_url, tmp_path):
    output = tmp_path / "response.bin"
    output.write_bytes(b"old content")

    result = run_client(f"{server_url}/slow", "-t", "0.1", "-o", output)

    assert result.returncode == 1, result.stderr
    assert b"timed out" in result.stderr
    assert b"Traceback" not in result.stderr
    assert output.read_bytes() == b"old content"


@pytest.mark.parametrize("timeout", ["0", "-1", "nan", "inf", "abc"])
def test_rejects_invalid_timeout(timeout):
    result = run_client("bad-url", "--timeout", timeout)

    assert result.returncode == 2, result.stderr
    assert b"timeout must be a positive, finite number" in result.stderr


def test_reports_timeout_outside_system_range(server_url):
    result = run_client(server_url, "--timeout", "1e100")

    assert result.returncode == 1, result.stderr
    assert b"timeout is too large" in result.stderr
    assert b"Traceback" not in result.stderr


def test_persists_cookies_and_respects_their_path(server_url, tmp_path):
    jar = tmp_path / "cookies.txt"
    result = run_client(f"{server_url}/set-cookie", "--cookie-jar", jar)
    assert result.returncode == 0, result.stderr
    assert jar.is_file()

    matching = run_client(f"{server_url}/cookies", "--cookie-jar", jar)
    assert matching.returncode == 0, matching.stderr
    assert matching.stdout == b"session=abc"

    outside = run_client(f"{server_url}/outside", "--cookie-jar", jar)
    assert outside.returncode == 0, outside.stderr
    assert outside.stdout == b""


def test_sends_manual_cookie(server_url):
    result = run_client(f"{server_url}/cookies", "-H", "Cookie: session=manual")

    assert result.returncode == 0, result.stderr
    assert result.stdout == b"session=manual"


def test_reports_corrupt_cookie_file(server_url, tmp_path):
    jar = tmp_path / "cookies.txt"
    jar.write_text("invalid cookies", encoding="utf-8")

    result = run_client(f"{server_url}/cookies", "--cookie-jar", jar)

    assert result.returncode == 1, result.stderr
    assert b"cookies.txt" in result.stderr
    assert b"Traceback" not in result.stderr
    assert jar.read_text(encoding="utf-8") == "invalid cookies"


def test_requires_separate_cookie_and_output_files(server_url, tmp_path):
    path = tmp_path / "combined"

    result = run_client(server_url, "--cookie-jar", path, "--output", path)

    assert result.returncode == 2, result.stderr
    assert b"--output and --cookie-jar require different files" in result.stderr
    assert not path.exists()
