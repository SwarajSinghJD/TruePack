from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from ...models import AnalyticsEvent, PromotionClick, PromotionImpression


class Command(BaseCommand):
    help = "Remove analytics events and unlink simulated ad engagement identities older than 90 days."

    @transaction.atomic
    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=90)
        deleted, _ = AnalyticsEvent.objects.filter(occurred_at__lt=cutoff).delete()
        unlinked = 0
        for model in (PromotionImpression, PromotionClick):
            unlinked += model.objects.filter(occurred_at__lt=cutoff, actor__isnull=False).update(
                actor=None, browser=None, account_actor=False,
            )
        self.stdout.write(f"Deleted {deleted} events and unlinked {unlinked} engagement records.")
