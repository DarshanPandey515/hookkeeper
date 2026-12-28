from uuid import UUID

from asgiref.sync import sync_to_async
from django.core.exceptions import RequestDataTooBig
from django.db import DatabaseError
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from backend.features.connections import source_signing_configuration

from .services import accept_provider_event
from .signatures import signature_is_valid


@csrf_exempt
@require_POST
async def ingest_webhook(request: HttpRequest, source_id: UUID) -> JsonResponse:
    try:
        return await receive_and_commit(request, source_id)
    except DatabaseError:
        return error_response(
            503, "storage_unavailable", "The event could not be saved. Retry this request."
        )
    except RequestDataTooBig:
        return error_response(413, "payload_too_large", "The webhook body exceeds 262144 bytes.")


async def receive_and_commit(request: HttpRequest, source_id: UUID) -> JsonResponse:
    source = await sync_to_async(source_signing_configuration)(source_id)
    if source is None:
        return error_response(404, "source_not_found", "This webhook source does not exist.")
    body = request.read(262_145)
    if len(body) > 262_144:
        return error_response(413, "payload_too_large", "The webhook body exceeds 262144 bytes.")
    headers = {name.lower(): value for name, value in request.headers.items()}
    if not signature_is_valid(source, body, headers, timezone.now().timestamp()):
        return error_response(
            401, "invalid_signature", "The provider signature is missing, invalid, or expired."
        )
    receipt = await sync_to_async(accept_provider_event)(source, body, headers)
    return JsonResponse(
        {"event_id": str(receipt.event_id), "duplicate": receipt.duplicate, "flags": receipt.flags}
    )


def error_response(status: int, code: str, message: str) -> JsonResponse:
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)
