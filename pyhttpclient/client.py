from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from threading import TIMEOUT_MAX

from aiohttp import ClientSession, ClientTimeout, DummyCookieJar

from .cookies import cookie_store


@asynccontextmanager
async def client_session(
    *, timeout: float = 10.0, cookie_jar: Path | None = None,
) -> AsyncIterator[ClientSession]:
    if timeout > TIMEOUT_MAX:
        raise ValueError("timeout is too large for this system")

    limits = ClientTimeout(total=None, connect=timeout, sock_connect=timeout, sock_read=timeout)
    with cookie_store(cookie_jar) as cookies:
        async with ClientSession(
            timeout=limits, cookie_jar=DummyCookieJar(), middlewares=(cookies,), trust_env=True,
        ) as session:
            yield session
