import argparse
import base64
import math
import re
from pathlib import Path

from .files import same_file


HTTP_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
HEADER_VALUE = re.compile(r"[\t\x20-\x7e\x80-\xff]*")


def parse_method(value: str) -> str:
    if not HTTP_TOKEN.fullmatch(value):
        raise argparse.ArgumentTypeError("invalid HTTP method")
    return value.upper()


def parse_header(value: str) -> tuple[str, str]:
    name, separator, content = value.partition(":")
    if not separator or not HTTP_TOKEN.fullmatch(name):
        raise argparse.ArgumentTypeError("expected a header in 'Name: Value' format")
    if not HEADER_VALUE.fullmatch(content):
        raise argparse.ArgumentTypeError("invalid HTTP header value")
    return name.lower(), content.strip(" \t")


def parse_timeout(value: str) -> float:
    message = "timeout must be a positive, finite number"
    try:
        seconds = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(message) from error
    if not math.isfinite(seconds) or seconds <= 0:
        raise argparse.ArgumentTypeError(message)
    return seconds


def parse_auth(value: str) -> str:
    if ":" not in value:
        raise argparse.ArgumentTypeError("expected credentials in 'USER:PASSWORD' format")
    encoded = base64.b64encode(value.encode("utf-8")).decode("ascii")
    return f"Basic {encoded}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send HTTP requests or connect to a WebSocket.")
    parser.add_argument("urls", nargs="+", metavar="url", help="HTTP(S) or WS(S) URL(s)")
    parser.add_argument(
        "-X", "--method", type=parse_method, default="GET",
        help="HTTP method (default: GET)",
    )
    parser.add_argument("-d", "--data", help="request body as UTF-8 text")
    parser.add_argument(
        "-H", "--header", type=parse_header, action="append", default=[],
        help="request header in 'Name: Value' format (repeatable)",
    )
    parser.add_argument(
        "-t", "--timeout", type=parse_timeout, default=10.0,
        help="connection and read timeout in seconds (default: %(default)g)",
    )
    parser.add_argument(
        "-o", "--output", type=Path, help="save the response body to this file",
    )
    parser.add_argument(
        "--cookie-jar", type=Path, help="load and save cookies in this file",
    )
    parser.add_argument(
        "-u", "--user", "--auth", type=parse_auth, metavar="USER:PASSWORD",
        help="HTTP Basic authentication",
    )
    args = parser.parse_intermixed_args()
    if args.output and len(args.urls) != 1:
        parser.error("--output requires a single URL")
    if args.output and args.cookie_jar:
        try:
            collision = same_file(args.output, args.cookie_jar)
        except (OSError, RuntimeError) as error:
            parser.error(f"cannot compare --output and --cookie-jar: {error}")
        if collision:
            parser.error("--output and --cookie-jar require different files")
    if args.user and "authorization" in dict(args.header):
        parser.error("--user and an Authorization header cannot be combined")
    return args
