from collections.abc import Iterator
from contextlib import contextmanager
from http.cookiejar import LoadError, MozillaCookieJar
from pathlib import Path

from requests import Session

from .files import temporary_path_for


@contextmanager
def cookie_session(path: Path | None) -> Iterator[Session]:
    with Session() as session:
        if path is None:
            yield session
            return

        jar = MozillaCookieJar(path)
        try:
            jar.load(ignore_discard=True)
        except FileNotFoundError:
            pass
        except UnicodeError as error:
            raise LoadError(f"invalid cookie file: {path}") from error

        session.cookies = jar
        yield session
        with temporary_path_for(path) as temporary_path:
            jar.save(temporary_path, ignore_discard=True)
