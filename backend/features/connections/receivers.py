import asyncio
import hmac

from asgiref.sync import sync_to_async
from django.conf import settings
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST


def receiver_behavior(name: str) -> tuple[int, int]:
    from .models import DestinationApp

    receiver = DestinationApp.objects.filter(builtin_receiver=name).first()
    return (
        (receiver.receiver_status, receiver.receiver_delay_milliseconds)
        if receiver is not None
        else (404, 0)
    )


@csrf_exempt
@require_POST
async def builtin_receiver(request: HttpRequest, name: str) -> JsonResponse:
    token = request.headers.get("x-internal-receiver-token", "")
    if (
        not settings.INTERNAL_RECEIVER_TOKEN
        or not token.isascii()
        or not hmac.compare_digest(token, settings.INTERNAL_RECEIVER_TOKEN)
    ):
        return JsonResponse(
            {
                "error": {
                    "code": "receiver_authentication_required",
                    "message": "The internal receiver token is invalid.",
                }
            },
            status=401,
        )
    status, delay = await sync_to_async(receiver_behavior)(name)
    if delay:
        await asyncio.sleep(delay / 1000)
    return JsonResponse({"receiver": name, "status": status}, status=status)
