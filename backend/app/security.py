"""Local-only request checks.

- Host header must name this machine (127.0.0.1 or localhost). This blocks DNS rebinding
  and requests addressed to any other host name or IP.
- A request whose Origin is not one of the app's own origins is refused (cross-site).
- Requests that the browser marks as cross-site (Sec-Fetch-Site) are refused.
"""

from __future__ import annotations

from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

LOCAL_HOSTNAMES = {"127.0.0.1", "localhost"}


def local_origins(port: int, dev_port: int = 5173) -> set[str]:
    origins = set()
    for name in ("127.0.0.1", "localhost"):
        origins.add(f"http://{name}:{port}")
        origins.add(f"http://{name}:{dev_port}")  # Vite dev server during development
    return origins


class LocalOnlyMiddleware:
    def __init__(self, app: ASGIApp, allowed_origins: set[str]) -> None:
        self.app = app
        self.allowed_origins = allowed_origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}

        host = headers.get("host", "")
        hostname = host.rsplit(":", 1)[0] if host and not host.startswith("[") else host
        if hostname not in LOCAL_HOSTNAMES:
            await PlainTextResponse("Host not allowed", status_code=400)(scope, receive, send)
            return

        origin = headers.get("origin")
        if origin is not None and origin not in self.allowed_origins:
            await PlainTextResponse("Cross-site request refused", status_code=403)(scope, receive, send)
            return

        if headers.get("sec-fetch-site") == "cross-site":
            await PlainTextResponse("Cross-site request refused", status_code=403)(scope, receive, send)
            return

        await self.app(scope, receive, send)
