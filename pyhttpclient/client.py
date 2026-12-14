import requests


def send_request(
    method: str, url: str, body: bytes | None, headers: dict[str, str]
) -> requests.Response:
    return requests.request(method, url, data=body, headers=headers, timeout=10)
