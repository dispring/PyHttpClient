from pathlib import Path

import requests

from .cookies import cookie_session


def send_request(
    method: str,
    url: str,
    *,
    body: bytes | None,
    headers: dict[str, str],
    timeout: float,
    cookie_jar: Path | None,
) -> requests.Response:
    with cookie_session(cookie_jar) as session:
        try:
            return session.request(method, url, data=body, headers=headers, timeout=timeout)
        except OverflowError as error:
            raise requests.RequestException("timeout is too large for this system") from error
