from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from discovery.models import Organization, OrganizationMembership, ProviderProfile, PublicationStatus

from ...models import PromotionCampaign, PromotionPlacement, ProviderSubscription, SubscriptionPlan


class Command(BaseCommand):
    help = "Add simulated campaigns and subscriptions to fictional providers in local development."

    def add_arguments(self, parser):
        parser.add_argument("--account", help="Existing local username to manage the two fictional organizations.")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG or settings.SETTINGS_MODULE != "config.settings.development":
            raise CommandError("Monetization demo data requires local development settings.")
        account = None
        if options["account"]:
            account = get_user_model().objects.filter(username=options["account"], is_active=True).first()
            if not account:
                raise CommandError("Choose an existing active local account.")

        call_command("seed_discovery", stdout=self.stdout)
        clinic = ProviderProfile.objects.select_related("category", "locality").get(
            is_demo=True, name="Olive Grove Veterinary Clinic",
        )
        shelter = ProviderProfile.objects.get(is_demo=True, name="Juniper Street Shelter")
        now = timezone.now()
        for provider, plan_code, surfaces in [
            (clinic, "growth", PromotionPlacement.Surface.values),
            (shelter, "community", [PromotionPlacement.Surface.HOME, PromotionPlacement.Surface.CATEGORY]),
        ]:
            Organization.objects.select_for_update().get(pk=provider.organization_id)
            campaign, _ = PromotionCampaign.objects.get_or_create(
                provider=provider, name=f"Demo campaign for {provider.name}",
                defaults={
                    "status": PromotionCampaign.Status.ACTIVE, "starts_at": now - timedelta(days=1),
                    "ends_at": now + timedelta(days=30), "impression_allocation": 200,
                },
            )
            for surface in surfaces:
                PromotionPlacement.objects.get_or_create(campaign=campaign, surface=surface)
            ProviderSubscription.objects.get_or_create(
                organization=provider.organization,
                defaults={
                    "plan": SubscriptionPlan.objects.get(code=plan_code), "starts_at": now - timedelta(days=1),
                    "welfare_eligibility_confirmed": plan_code == "community",
                },
            )
            if account:
                OrganizationMembership.objects.get_or_create(
                    organization=provider.organization, user=account,
                    defaults={"role": OrganizationMembership.Role.OWNER},
                )

        if not ProviderProfile.objects.filter(is_demo=True, name="Cedar Veterinary Clinic").exists():
            ProviderProfile.objects.create(
                organization=Organization.objects.create(name="Cedar Veterinary Clinic"),
                name="Cedar Veterinary Clinic", category=clinic.category, locality=clinic.locality,
                description="A fictional clinic for testing veterinary discovery and profile placements.",
                contact_email="cedar-demo@example.test", status=PublicationStatus.APPROVED, is_demo=True,
            )
        self.stdout.write(self.style.SUCCESS("Simulated campaigns and subscriptions are ready for the fictional providers."))
