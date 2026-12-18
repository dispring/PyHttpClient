import asyncio
import sys
from argparse import Namespace
from urllib.parse import urlsplit

from aiohttp import ClientError, TooManyRedirects

from .arguments import parse_args
from .client import client_session
from .cookies import reject_cookie_output
from .output import write_body
from .websocket import exchange


async def run(args: Namespace) -> None:
    if args.output is not None:
        reject_cookie_output(args.output)
    body = args.data.encode("utf-8") if args.data is not None else None
    headers = dict(args.header)
    if args.user:
        headers["authorization"] = args.user

    async with client_session(timeout=args.timeout, cookie_jar=args.cookie_jar) as session:
        for url in args.urls:
            if urlsplit(url).scheme.lower() in {"ws", "wss"}:
                if args.method != "GET":
                    raise ValueError("WebSocket handshake requires GET")
                await exchange(session, url, args.data, headers, args.timeout, args.output)
                continue

            async with session.request(
                args.method, url, data=body, headers=headers, allow_redirects=True, max_redirects=30,
            ) as response:
                await write_body(response.content.iter_chunked(64 * 1024), args.output)
                response.raise_for_status()


def main() -> int:
    args = parse_args()
    try:
        asyncio.run(run(args))
    except TimeoutError:
        print("Error: request timed out", file=sys.stderr)
        return 1
    except TooManyRedirects:
        print("Error: too many redirects", file=sys.stderr)
        return 1
    except (ClientError, OSError, ValueError, OverflowError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0
