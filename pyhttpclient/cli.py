import argparse
import sys

from requests import RequestException

from .client import get


def main() -> int:
    parser = argparse.ArgumentParser(description="Send an HTTP request.")
    parser.add_argument("url", help="URL starting with http:// or https://")
    args = parser.parse_args()

    try:
        response = get(args.url)
        sys.stdout.buffer.write(response.content)
        sys.stdout.buffer.flush()
        response.raise_for_status()
    except (RequestException, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0
