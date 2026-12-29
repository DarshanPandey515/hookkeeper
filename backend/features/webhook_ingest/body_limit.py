import json

from asgiref.typing import (
    ASGI3Application,
    ASGIReceiveCallable,
    ASGIReceiveEvent,
    ASGISendCallable,
    Scope,
)


class IncomingBodyTooLarge(Exception):
    pass


class LimitIncomingBody:
    def __init__(self, application: ASGI3Application) -> None:
        self.application = application

    async def __call__(
        self, scope: Scope, receive: ASGIReceiveCallable, send: ASGISendCallable
    ) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/in/"):
            await self.application(scope, receive, send)
            return
        received_bytes = 0

        async def receive_bounded() -> ASGIReceiveEvent:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > 262_144:
                    raise IncomingBodyTooLarge
            return message

        try:
            await self.application(scope, receive_bounded, send)
        except IncomingBodyTooLarge:
            body = json.dumps(
                {
                    "error": {
                        "code": "payload_too_large",
                        "message": "The webhook body exceeds 262144 bytes.",
                    }
                }
            ).encode()
            await send(
                {
                    "type": "http.response.start",
                    "status": 413,
                    "headers": [(b"content-type", b"application/json")],
                    "trailers": False,
                }
            )
            await send({"type": "http.response.body", "body": body, "more_body": False})
