from collections.abc import AsyncIterator
from pathlib import Path

from aiohttp import ClientError, ClientSession, ClientWebSocketResponse, ClientWSTimeout, WSMsgType

from .output import write_body


async def messages(socket: ClientWebSocketResponse, single_reply: bool) -> AsyncIterator[bytes]:
    async for message in socket:
        if message.type == WSMsgType.ERROR:
            raise ClientError(f"WebSocket: {message.data}")
        if message.type == WSMsgType.TEXT:
            yield message.data.encode("utf-8")
        elif message.type == WSMsgType.BINARY:
            yield message.data
        else:
            continue
        if single_reply:
            return

    if socket.exception() is not None:
        raise ClientError(f"WebSocket: {socket.exception()}")
    if socket.close_code not in {1000, 1001, 1005}:
        raise ClientError(f"WebSocket closed with code {socket.close_code}")
    if single_reply:
        raise ClientError("WebSocket closed before replying")


async def exchange(
    session: ClientSession, url: str, data: str | None, headers: dict[str, str],
    timeout: float, output: Path | None,
) -> None:
    limits = ClientWSTimeout(ws_receive=timeout, ws_close=timeout)
    async with session.ws_connect(url, headers=headers, timeout=limits) as socket:
        if data is not None:
            await socket.send_str(data)
        await write_body(messages(socket, single_reply=data is not None), output)
