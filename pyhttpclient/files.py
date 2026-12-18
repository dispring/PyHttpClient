from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile


def same_file(first: Path, second: Path) -> bool:
    try:
        return first.samefile(second)
    except FileNotFoundError:
        return first.resolve() == second.resolve()


@contextmanager
def temporary_path_for(destination: Path) -> Iterator[Path]:
    with NamedTemporaryFile(dir=destination.parent, delete=False) as temporary:
        path = Path(temporary.name)
    try:
        yield path
        path.replace(destination)
    finally:
        path.unlink(missing_ok=True)
