import sys
from collections.abc import AsyncIterable
from pathlib import Path
from typing import BinaryIO

from .cookies import reject_cookie_output
from .files import temporary_path_for


async def write_chunks(chunks: AsyncIterable[bytes], stream: BinaryIO) -> None:
    async for chunk in chunks:
        stream.write(chunk)
        stream.flush()


async def write_body(chunks: AsyncIterable[bytes], destination: Path | None) -> None:
    if destination is not None:
        with temporary_path_for(destination) as temporary_path:
            with temporary_path.open("wb") as stream:
                await write_chunks(chunks, stream)
            reject_cookie_output(destination)
    else:
        await write_chunks(chunks, sys.stdout.buffer)
