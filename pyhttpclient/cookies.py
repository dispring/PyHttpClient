from collections.abc import Iterator
from contextlib import contextmanager
from email.message import Message
from http.cookiejar import LoadError, MozillaCookieJar
from pathlib import Path
from stat import S_ISREG
from urllib.request import Request

from aiohttp import ClientRequest, ClientResponse, ClientHandlerType

from .files import temporary_path_for


def reject_cookie_output(path: Path) -> None:
    signatures = (b"# Netscape HTTP Cookie File", b"# HTTP Cookie File")
    try:
        if not S_ISREG(path.stat().st_mode):
            return
        with path.open("rb") as stream:
            header = stream.read(max(map(len, signatures)))
    except FileNotFoundError:
        return
    if header.startswith(signatures):
        raise ValueError(f"--output cannot overwrite a cookie file: {path}")


class CookieResponse:
    def __init__(self, response: ClientResponse):
        self.headers = Message()
        for value in response.headers.getall("Set-Cookie", ()):
            self.headers.add_header("Set-Cookie", value)

    def info(self) -> Message:
        return self.headers


class CookieStore:
    def __init__(self, jar: MozillaCookieJar):
        self.jar = jar
        self.received_response = False

    async def __call__(self, request: ClientRequest, handler: ClientHandlerType) -> ClientResponse:
        cookie_request = Request(str(request.url), headers=dict(request.headers))
        self.jar.add_cookie_header(cookie_request)
        if cookie_header := cookie_request.get_header("Cookie"):
            request.headers["Cookie"] = cookie_header

        response = await handler(request)
        self.received_response = True
        self.jar.extract_cookies(CookieResponse(response), cookie_request)
        return response


@contextmanager
def cookie_store(path: Path | None) -> Iterator[CookieStore]:
    jar = MozillaCookieJar(path)
    if path is not None:
        try:
            jar.load(ignore_discard=True)
        except FileNotFoundError:
            pass
        except UnicodeError as error:
            raise LoadError(f"invalid cookie file: {path}") from error

    store = CookieStore(jar)
    try:
        yield store
    finally:
        if path is not None and store.received_response:
            with temporary_path_for(path) as temporary_path:
                jar.save(temporary_path, ignore_discard=True)
