import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


def save_body(body: bytes, destination: Path) -> None:
    temporary = NamedTemporaryFile(dir=destination.parent, delete=False)
    temporary_path = Path(temporary.name)
    try:
        with temporary:
            temporary.write(body)
        temporary_path.replace(destination)
    finally:
        temporary_path.unlink(missing_ok=True)


def write_body(body: bytes, destination: Path | None) -> None:
    if destination is not None:
        save_body(body, destination)
    else:
        sys.stdout.buffer.write(body)
        sys.stdout.buffer.flush()
