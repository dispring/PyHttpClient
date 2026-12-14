import requests


def send_request(
    method: str, url: str, body: bytes | None, headers: dict[str, str], timeout: float
) -> requests.Response:
    try:
        return requests.request(method, url, data=body, headers=headers, timeout=timeout)
    except OverflowError as error:
        raise requests.RequestException("timeout is too large for this system") from error
