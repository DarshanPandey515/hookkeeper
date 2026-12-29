from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from django.db import IntegrityError, transaction

from backend.features.connections import (
    SourceSigningConfiguration,
    destination_ids_for_source,
    lock_destination,
)
from backend.features.delivery import create_event_deliveries

from .parsing import classify_event, masked_headers


@dataclass(frozen=True)
class IngestReceipt:
    event_id: UUID
    duplicate: bool
    flags: tuple[str, ...]


def existing_receipt(source_id: UUID, external_id: str | None) -> IngestReceipt | None:
    from .models import IncomingEvent

    if external_id is None:
        return None
    event = IncomingEvent.objects.filter(source_id=source_id, external_id=external_id).first()
    if event is None:
        return None
    return IngestReceipt(event.id, True, tuple(event.flags))


@transaction.atomic
def accept_provider_event(
    source: SourceSigningConfiguration, body: bytes, headers: Mapping[str, str]
) -> IngestReceipt:
    from .models import IncomingEvent

    classification = classify_event(source.provider, body, headers)
    existing = existing_receipt(source.id, classification.external_id)
    if existing is not None:
        return existing
    destinations = [lock_destination(app_id) for app_id in destination_ids_for_source(source.id)]
    flags = classification.flags + (() if destinations else ("no_route",))
    try:
        with transaction.atomic():
            event = IncomingEvent.objects.create(
                source_id=source.id,
                external_id=classification.external_id,
                raw_body=body,
                content_type=headers.get("content-type", "application/octet-stream")[:200],
                masked_headers=masked_headers(headers),
                event_type=classification.event_type,
                flags=list(flags),
            )
    except IntegrityError:
        existing = existing_receipt(source.id, classification.external_id)
        if existing is None:
            raise
        return existing
    create_event_deliveries(event.id, destinations)
    return IngestReceipt(event.id, False, flags)
