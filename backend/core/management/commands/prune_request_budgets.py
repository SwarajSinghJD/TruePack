from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import RequestBudget


class Command(BaseCommand):
    help = "Delete expired account rate-limit counters."

    def handle(self, *args, **options):
        count, _ = RequestBudget.objects.filter(expires_at__lte=timezone.now()).delete()
        self.stdout.write(f"Deleted {count} expired request counters.")
