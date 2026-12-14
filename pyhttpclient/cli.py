import sys

from requests import RequestException, Timeout

from .arguments import parse_args
from .client import send_request
from .output import write_body


def main() -> int:
    args = parse_args()
    body = args.data.encode("utf-8") if args.data is not None else None

    try:
        response = send_request(
            args.method,
            args.url,
            body=body,
            headers=dict(args.header),
            timeout=args.timeout,
            cookie_jar=args.cookie_jar,
        )
        write_body(response.content, args.output)
        response.raise_for_status()
    except Timeout:
        print("Error: request timed out", file=sys.stderr)
        return 1
    except (RequestException, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0
