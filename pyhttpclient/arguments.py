import argparse
import math
import re
from os.path import abspath
from pathlib import Path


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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send an HTTP request.")
    parser.add_argument("url", help="URL starting with http:// or https://")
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
    args = parser.parse_args()
    if args.output and args.cookie_jar:
        if Path(abspath(args.output)) == Path(abspath(args.cookie_jar)):
            parser.error("--output and --cookie-jar require different files")
    return args
