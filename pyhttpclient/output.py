import sys
from pathlib import Path

from .files import temporary_path_for


def write_body(body: bytes, destination: Path | None) -> None:
    if destination is not None:
        with temporary_path_for(destination) as temporary_path:
            temporary_path.write_bytes(body)
    else:
        sys.stdout.buffer.write(body)
        sys.stdout.buffer.flush()
