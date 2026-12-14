from __future__ import annotations

import asyncio
from http import HTTPStatus
from urllib.parse import urlsplit

from parser.review.app import app

MAX_BODY_BYTES = 2_000_000


async def _serve_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    response_started = False
    response_status = 500
    response_headers: list[tuple[bytes, bytes]] = []
    response_body = bytearray()
    try:
        request_line = await asyncio.wait_for(reader.readline(), timeout=20)
        if not request_line:
            return
        method, target, version = request_line.decode("latin-1").strip().split(" ", 2)
        headers: list[tuple[bytes, bytes]] = []
        header_map: dict[str, str] = {}
        while True:
            line = await asyncio.wait_for(reader.readline(), timeout=20)
            if line in (b"\r\n", b"\n", b""):
                break
            key, _, value = line.decode("latin-1").partition(":")
            headers.append((key.strip().lower().encode("latin-1"), value.strip().encode("latin-1")))
            header_map[key.strip().lower()] = value.strip()
        length = int(header_map.get("content-length", "0"))
        if length > MAX_BODY_BYTES:
            body = b"Request body too large"
            writer.write(b"HTTP/1.1 413 Payload Too Large\r\nConnection: close\r\nContent-Length: " +
                         str(len(body)).encode() + b"\r\n\r\n" + body)
            await writer.drain()
            return
        request_body = await reader.readexactly(length) if length else b""
        parsed = urlsplit(target)
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": version.removeprefix("HTTP/"), "method": method.upper(),
            "scheme": "http", "path": parsed.path, "raw_path": parsed.path.encode("utf-8"),
            "query_string": parsed.query.encode("ascii", "ignore"), "root_path": "",
            "headers": headers, "client": writer.get_extra_info("peername"),
            "server": writer.get_extra_info("sockname"), "extensions": {},
        }
        received = False
        response_done = asyncio.Event()

        async def receive() -> dict:
            nonlocal received
            if not received:
                received = True
                return {"type": "http.request", "body": request_body, "more_body": False}
            await response_done.wait()
            return {"type": "http.disconnect"}

        async def send(message: dict) -> None:
            nonlocal response_started, response_status, response_headers
            if message["type"] == "http.response.start":
                response_started = True
                response_status = message["status"]
                response_headers = list(message.get("headers", []))
            elif message["type"] == "http.response.body":
                response_body.extend(message.get("body", b""))
                if not message.get("more_body", False):
                    response_done.set()

        try:
            await app(scope, receive, send)
        finally:
            response_done.set()
        if not response_started:
            raise RuntimeError("ASGI app did not start an HTTP response")
        reason = HTTPStatus(response_status).phrase
        headers_out = list(response_headers)
        if not any(key.lower() == b"content-length" for key, _ in headers_out):
            headers_out.append((b"content-length", str(len(response_body)).encode("ascii")))
        headers_out.append((b"connection", b"close"))
        writer.write(f"HTTP/1.1 {response_status} {reason}\r\n".encode("ascii"))
        for key, value in headers_out:
            writer.write(key + b": " + value + b"\r\n")
        writer.write(b"\r\n" + response_body)
        await writer.drain()
    except (asyncio.IncompleteReadError, asyncio.TimeoutError, ValueError, UnicodeError):
        if not writer.is_closing():
            body = b"Bad request"
            writer.write(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\nContent-Length: " +
                         str(len(body)).encode() + b"\r\n\r\n" + body)
            await writer.drain()
    except Exception:
        if not writer.is_closing():
            body = b"Internal server error"
            writer.write(b"HTTP/1.1 500 Internal Server Error\r\nConnection: close\r\nContent-Length: " +
                         str(len(body)).encode() + b"\r\n\r\n" + body)
            await writer.drain()
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass


async def _serve(port: int) -> None:
    server = await asyncio.start_server(_serve_client, "127.0.0.1", port, limit=MAX_BODY_BYTES + 65536)
    print(f"Review UI: http://127.0.0.1:{port}")
    async with server:
        await server.serve_forever()


def serve(port: int = 4400) -> None:
    asyncio.run(_serve(port))
