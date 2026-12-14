import sys

from requests import RequestException

from .arguments import parse_args
from .client import send_request


def main() -> int:
    args = parse_args()
    body = args.data.encode("utf-8") if args.data is not None else None

    try:
        response = send_request(args.method, args.url, body, dict(args.header))
        sys.stdout.buffer.write(response.content)
        sys.stdout.buffer.flush()
        response.raise_for_status()
    except (RequestException, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0
