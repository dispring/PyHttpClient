import requests


def get(url: str) -> requests.Response:
    return requests.get(url, timeout=10)
