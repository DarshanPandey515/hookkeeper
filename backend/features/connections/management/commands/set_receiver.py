from django.core.management.base import BaseCommand, CommandError, CommandParser

from ...models import DestinationApp


class Command(BaseCommand):
    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("name", choices=["orders", "analytics"])
        parser.add_argument("--status", type=int, choices=[200, 500, 503], default=200)
        parser.add_argument("--delay-ms", type=int, default=0)

    def handle(self, *args: object, **options: object) -> None:
        delay = options["delay_ms"]
        status = options["status"]
        name = options["name"]
        if not isinstance(delay, int) or not 0 <= delay <= 30000:
            raise CommandError("Receiver delay must be an integer from 0 to 30000 milliseconds.")
        count = DestinationApp.objects.filter(builtin_receiver=name).update(
            receiver_status=status, receiver_delay_milliseconds=delay
        )
        if count == 0:
            raise CommandError("The built-in receiver does not exist; run seed_demo first.")
        self.stdout.write(f"{name} will respond {status} after {delay} milliseconds.")
