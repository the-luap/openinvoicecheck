import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from oic.connections import sync


class Command(BaseCommand):
    help = "Run explicitly configured pilot connections only"

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, once, **options):
        scheduled = {}
        while True:
            if not once:
                close_old_connections()
            failed = []
            for name, interval in (("bank", 3), ("erp", 300), ("mail", 60)):
                if (
                    name in settings.CONNECTIONS
                    and scheduled.get(name, 0) <= time.monotonic()
                ):
                    if not sync(name):
                        self.stderr.write(
                            f"{name} · Check failed. See the connections guide."
                        )
                        failed.append(name)
                    scheduled[name] = time.monotonic() + interval
            if once:
                if failed:
                    raise CommandError("Connection check failed.")
                return
            time.sleep(3)
