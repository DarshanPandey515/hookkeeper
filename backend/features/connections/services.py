from uuid import UUID

from .types import Destination, Provider, SourceSigningConfiguration


def source_signing_configuration(source_id: UUID) -> SourceSigningConfiguration | None:
    from .models import WebhookSource

    source = WebhookSource.objects.filter(pk=source_id).first()
    if source is None:
        return None
    return SourceSigningConfiguration(source.id, Provider(source.provider), source.signing_secret)


def destination_ids_for_source(source_id: UUID) -> tuple[UUID, ...]:
    from .models import WebhookRoute

    return tuple(
        WebhookRoute.objects.filter(source_id=source_id, enabled=True)
        .order_by("app_id")
        .values_list("app_id", flat=True)
    )


def lock_destination(app_id: UUID) -> Destination:
    from .models import DestinationApp

    app = DestinationApp.objects.select_for_update().get(pk=app_id)
    return Destination(app.id, app.url, app.paused_at is not None, app.builtin_receiver)
