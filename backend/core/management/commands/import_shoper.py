import json
import os
import time

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError
from rest_framework.exceptions import ValidationError

from core.shoper import import_newer_orders


class Command(BaseCommand):
    help = (
        "Pobiera zamówienia Shopera nowsze niż ostatnie zapisane, zatwierdza je "
        "i uzgadnia statusy już zapisanych zamówień. Pusta baza nie ściąga historii."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--user",
            default="",
            help="Login użytkownika. Domyślnie ADMIN_USERNAME albo admin.",
        )
        parser.add_argument(
            "--loop",
            action="store_true",
            help="Powtarzaj odczyt, aż proces zostanie zatrzymany.",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=60,
            help="Sekundy między odczytami w trybie --loop.",
        )

    def handle(self, **options):
        user = self._user(options["user"])
        interval = max(15, options["interval"])
        if not options["loop"]:
            self._once(user)
            return
        while True:
            try:
                self._once(user)
            except (ValidationError, DatabaseError) as exc:
                detail = getattr(exc, "detail", exc)
                self.stderr.write(str(detail))
            time.sleep(interval)

    def _user(self, username):
        login = username or os.environ.get("ADMIN_USERNAME", "admin")
        user = get_user_model().objects.filter(username=login, is_active=True).first()
        if user is None:
            raise CommandError("Brak aktywnego użytkownika o tym loginie.")
        return user

    def _once(self, user):
        result = import_newer_orders(user)
        self.stdout.write(
            json.dumps(
                {
                    "watermark": result["watermark"],
                    "imported": [row["number"] for row in result["imported"]],
                    "errors": result["errors"],
                    "statuses": result["statuses"],
                },
                ensure_ascii=False,
            )
        )
