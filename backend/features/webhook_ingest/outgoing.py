from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class OutgoingEvent:
    id: UUID
    body: bytes
    content_type: str


def get_outgoing_event(event_id: UUID) -> OutgoingEvent:
    from .models import IncomingEvent

    event = IncomingEvent.objects.get(pk=event_id)
    if event.raw_body is None:
        raise ValueError("The original event payload has expired.")
    return OutgoingEvent(event.id, bytes(event.raw_body), event.content_type)


def lock_incoming_event(event_id: UUID) -> None:
    from .models import IncomingEvent

    IncomingEvent.objects.select_for_update().values("id").get(pk=event_id)


def record_event_completion(event_id: UUID, completed_at: datetime | None) -> None:
    from .models import IncomingEvent

    IncomingEvent.objects.filter(pk=event_id).update(all_terminal_at=completed_at)
