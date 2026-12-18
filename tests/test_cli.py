import asyncio
import os
import queue
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


class ServerHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/auth":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(self.headers.get("Authorization", "").encode("ascii"))
            return

        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/cookies")
            self.send_header("Set-Cookie", "redirected=yes; Path=/cookies")
            self.end_headers()
            return

        if self.path == "/loop":
            self.send_response(302)
            self.send_header("Location", "/loop")
            self.end_headers()
            return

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

        if self.path == "/partial":
            self.send_response(200)
            self.send_header("Content-Length", "6")
            self.end_headers()
            self.wfile.write(b"one")
            self.wfile.flush()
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
        if self.path == "/redirect-post":
            self.send_response(307)
            self.send_header("Location", "/")
            self.end_headers()
            return
        header = self.headers.get("X-Test", "").encode("ascii")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(header + b"\n" + body)

    def do_PUT(self):
        self.send_response(204)
        self.end_headers()

    def log_message(self, format, *args):
        pass


@contextmanager
def serve(handler):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()


@pytest.fixture(scope="module")
def server_url():
    with serve(ServerHandler) as url:
        yield url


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


def test_streaming_timeout_preserves_existing_output(server_url, tmp_path):
    output = tmp_path / "response.bin"
    output.write_bytes(b"old content")

    result = run_client(f"{server_url}/partial", "-t", "0.2", "-o", output)

    assert result.returncode == 1, result.stderr
    assert b"timed out" in result.stderr
    assert output.read_bytes() == b"old content"
    assert list(tmp_path.iterdir()) == [output]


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


def test_rejects_output_alias_of_cookie_jar(server_url, tmp_path):
    jar = tmp_path / "cookies.txt"
    jar.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    output = tmp_path / "response"
    try:
        os.link(jar, output)
    except OSError:
        if os.name != "nt":
            pytest.skip("hard links are unavailable")
        output = type(jar)("\\\\?\\" + str(jar))

    result = run_client(f"{server_url}/binary", "--cookie-jar", jar, "-o", output)

    assert result.returncode == 2, result.stderr
    assert jar.read_text(encoding="utf-8") == "# Netscape HTTP Cookie File\n"
    assert jar.read_bytes() == output.read_bytes()


@pytest.mark.parametrize("signature", ["# Netscape HTTP Cookie File", "# HTTP Cookie File"])
def test_output_does_not_replace_existing_cookie_file(server_url, tmp_path, signature):
    jar = tmp_path / "cookies.txt"
    jar.write_text(signature + "\n", encoding="utf-8")

    result = run_client(f"{server_url}/binary", "-o", jar)

    assert result.returncode != 0, result.stderr
    assert jar.read_text(encoding="utf-8") == signature + "\n"
    assert b"cookie" in result.stderr.lower()


def test_output_preserves_cookie_file_created_during_stream(tmp_path):
    from pyhttpclient.output import write_body

    output = tmp_path / "response"
    cookie_file = b"# Netscape HTTP Cookie File\n"

    async def chunks():
        yield b"one"
        output.write_bytes(cookie_file)
        yield b"two"

    with pytest.raises(ValueError, match="cannot overwrite a cookie file"):
        asyncio.run(write_body(chunks(), output))

    assert output.read_bytes() == cookie_file
    assert list(tmp_path.iterdir()) == [output]


def test_basic_auth(server_url):
    result = run_client(f"{server_url}/auth", "-u", "alice:p:a:ss")

    assert result.returncode == 0, result.stderr
    assert result.stdout == b"Basic YWxpY2U6cDphOnNz"


@pytest.mark.parametrize("options", [["-u", "alice"], ["-u", "a:b", "-H", "Authorization: other"]])
def test_rejects_invalid_auth(options):
    result = run_client("bad-url", *options)

    assert result.returncode == 2, result.stderr
    assert b"Traceback" not in result.stderr


def test_follows_redirect_and_sends_new_cookie(server_url, tmp_path):
    jar = tmp_path / "cookies.txt"
    result = run_client(f"{server_url}/redirect", "--cookie-jar", jar)

    assert result.returncode == 0, result.stderr
    assert result.stdout == b"redirected=yes"
    assert b"redirected" in jar.read_bytes()


def test_redirect_loop_reports_error(server_url):
    result = run_client(f"{server_url}/loop")

    assert result.returncode == 1, result.stderr
    assert b"redirect" in result.stderr.lower()
    assert b"Traceback" not in result.stderr


def test_redirect_preserves_post_body(server_url):
    result = run_client(f"{server_url}/redirect-post", "-X", "POST", "-d", "hello")

    assert result.returncode == 0, result.stderr
    assert result.stdout == b"\nhello"


def test_redirect_does_not_forward_basic_auth_to_another_origin(server_url):
    class RedirectHandler(ServerHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", f"{server_url}/auth")
            self.end_headers()

    with serve(RedirectHandler) as url:
        result = run_client(url, "-u", "alice:password")

    assert result.returncode == 0, result.stderr
    assert result.stdout == b""


class PersistentHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        body = f"{self.client_address[1]}\n".encode("ascii")
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


@pytest.fixture
def persistent_server():
    with serve(PersistentHandler) as url:
        yield url


def test_keep_alive_reuses_connection(persistent_server):
    result = run_client(persistent_server, persistent_server)

    assert result.returncode == 0, result.stderr
    ports = result.stdout.splitlines()
    assert len(ports) == 2
    assert ports[0] == ports[1]


def test_multiple_urls_cannot_share_output_file(persistent_server, tmp_path):
    output = tmp_path / "combined"
    result = run_client(persistent_server, "-o", output, persistent_server)

    assert result.returncode == 2, result.stderr
    assert not output.exists()


def test_streams_stdout_before_response_finishes():
    release = threading.Event()

    class StreamingHandler(PersistentHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", "6")
            self.end_headers()
            self.wfile.write(b"one")
            self.wfile.flush()
            if release.wait(5):
                self.wfile.write(b"two")

    with serve(StreamingHandler) as url:
        with subprocess.Popen(
            [sys.executable, "-m", "pyhttpclient", url],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ) as process:
            first = queue.Queue()
            reader = threading.Thread(target=lambda: first.put(process.stdout.read(3)), daemon=True)
            reader.start()
            try:
                assert first.get(timeout=3) == b"one"
                release.set()
                stdout, stderr = process.communicate(timeout=5)
                assert stdout == b"two"
                assert process.returncode == 0, stderr
            finally:
                release.set()
                if process.poll() is None:
                    process.kill()
                reader.join(timeout=5)


def test_async_session_allows_concurrent_requests():
    from pyhttpclient.client import client_session

    barrier = threading.Barrier(2, timeout=3)

    class ConcurrentHandler(PersistentHandler):
        def do_GET(self):
            barrier.wait()
            super().do_GET()

    async def scenario(url):
        async with client_session(timeout=5) as session:
            async def fetch():
                async with session.get(url) as response:
                    return await response.read()

            first, second = await asyncio.gather(fetch(), fetch())
            assert first.strip().isdigit()
            assert second.strip().isdigit()
            assert first != second

    with serve(ConcurrentHandler) as url:
        asyncio.run(scenario(url))


@pytest.mark.parametrize("mode", ["send", "listen", "close", "error"])
def test_websocket_sends_text_and_receives_binary(mode, tmp_path):
    from aiohttp import web

    auth_headers = []

    async def echo(request):
        auth_headers.append(request.headers.get("Authorization"))
        websocket = web.WebSocketResponse()
        await websocket.prepare(request)
        if mode in {"send", "close"}:
            message = await websocket.receive_str()
            if mode == "send":
                await websocket.send_bytes(message.encode("utf-8") + b"\x00\xff")
        elif mode == "listen":
            await websocket.send_str("привет")
            await websocket.send_bytes(b"\x00\xff")
        await websocket.close(code=1011 if mode == "error" else 1000)
        return websocket

    async def scenario():
        app = web.Application()
        app.router.add_get("/ws", echo)
        runner = web.AppRunner(app)
        await runner.setup()
        try:
            site = web.TCPSite(runner, "127.0.0.1", 0)
            await site.start()
            host, port = runner.addresses[0]
            options = ["-u", "alice:password"]
            if mode in {"send", "close"}:
                options.extend(["-d", "привет"])
            if mode == "listen":
                output = tmp_path / "messages.bin"
                options.extend(["-o", str(output)])
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "pyhttpclient", f"ws://{host}:{port}/ws",
                *options, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=10)
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()
            assert auth_headers == ["Basic YWxpY2U6cGFzc3dvcmQ="]
            expected = "привет".encode("utf-8") + b"\x00\xff"
            if mode == "send":
                assert process.returncode == 0, stderr
                assert stdout == expected
            elif mode == "listen":
                assert process.returncode == 0, stderr
                assert stdout == b""
                assert output.read_bytes() == expected
            else:
                assert process.returncode == 1, stderr
                assert b"WebSocket closed" in stderr
                assert b"Traceback" not in stderr
        finally:
            await runner.cleanup()

    asyncio.run(scenario())
