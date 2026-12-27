from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from discovery.models import (
    AdoptionListing, Breed, Listing, Locality, Organization, ProviderCategory, ProviderProfile,
    PublicationStatus, ServiceOffering,
)


PROFILES = [
    ("Copperleaf Retrievers", "breeders", "baner", "Golden Retriever and Labrador breeding with home socialization and scheduled visits.", "Meet the breeder", "Visits by prior appointment."),
    ("Fernhill Companion Dogs", "breeders", "undri", "A small Golden Retriever breeding program with planned litters and early socialization.", "Breed introduction visit", "Ask about current availability."),
    ("Juniper Street Shelter", "shelters", "kothrud", "Foster-based rescue, rehabilitation and adoption planning for companion animals.", "Shelter visits", "Visits are arranged after an initial inquiry."),
    ("Bright Window Adoption Centre", "adoption-centres", "hadapsar", "Adoption matching and follow-up support for dogs and cats.", "Adoption orientation", "First meetings include an adoption conversation."),
    ("Olive Grove Veterinary Clinic", "veterinary", "kalyani-nagar", "Veterinary consultations, preventive care, diagnostics and dentistry for cats and dogs.", "Preventive care appointments", "Routine visits by appointment. Ask the clinic about urgent care."),
    ("Moss & Bowl Pet Shop", "pet-shops", "viman-nagar", "Pet food, dietary essentials and everyday care supplies.", "Food and everyday supplies", "Inquire about product availability."),
    ("Linen Lead Studio", "accessories", "koregaon-park", "Everyday leads, harnesses, beds and travel accessories.", "Harness fittings", "Ask about available sizes before visiting."),
    ("Quiet Coat Grooming", "grooming", "aundh", "Low-stress dog grooming and coat care with individual appointment slots.", "Bath and coat care", "Tell the groomer about coat condition and handling preferences."),
    ("Kind Cue Training", "training", "shivajinagar", "Reward-based puppy training and coaching for everyday manners.", "Puppy foundations", "Bring your questions about routines and socialization."),
    ("Harbour Hill Boarding", "boarding", "wakad", "Overnight dog boarding with rest breaks and supervised outdoor time.", "Overnight boarding", "Ask about vaccinations and a trial visit."),
    ("Willow Walk Pet Sitting", "pet-sitting", "kharadi", "At-home visits, feeding, and familiar walks for cats and dogs.", "Home visits", "Set up a meet-and-greet before booking."),
    ("Open Paws Welfare Collective", "welfare", "hadapsar", "Community animal welfare outreach, foster coordination and volunteer support.", "Volunteer orientation", "Inquire for upcoming sessions."),
]


class Command(BaseCommand):
    help = "Add fictional Pune providers and listings for local development."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG or settings.SETTINGS_MODULE != "config.settings.development":
            raise CommandError("Discovery seed data is allowed only with TruePack development settings.")
        golden = Breed.objects.get(slug="golden-retriever")
        labrador = Breed.objects.get(slug="labrador")
        providers = {}
        for name, category, locality, description, title, booking in PROFILES:
            profile = ProviderProfile.objects.filter(is_demo=True, name=name).first()
            if profile is None:
                breed_details = {}
                if category == "breeders":
                    breed_details = {
                        "experience_years": 6 if name.startswith("Copperleaf") else 4,
                        "breeding_practices": "Scheduled litters, early socialization and visits by appointment.",
                        "health_screening": "The breeder reports hip, elbow and eye screening on parent dogs.",
                        "documentation": "The breeder reports that veterinary certificates and pedigree records are available to review.",
                    }
                profile = ProviderProfile.objects.create(
                    organization=Organization.objects.create(name=name),
                    name=name, category=ProviderCategory.objects.get(slug=category),
                    locality=Locality.objects.get(city__slug="pune", slug=locality),
                    description=description, contact_email="discovery-demo@example.test",
                    status=PublicationStatus.APPROVED, is_demo=True, **breed_details,
                )
                if category == "breeders":
                    profile.breeds.add(golden)
                    if name.startswith("Copperleaf"):
                        profile.breeds.add(labrador)
            providers[category] = profile
            listing, created = Listing.objects.get_or_create(
                provider=profile, kind=Listing.Kind.SERVICE, title=title,
                defaults={"description": booking, "status": PublicationStatus.APPROVED},
            )
            if created:
                ServiceOffering.objects.create(listing=listing, booking_notes=booking)

        for category, name, breed, age, description in [
            ("shelters", "Miso", "indie-dog", 11, "A curious young dog who enjoys gentle walks and a quiet place to settle."),
            ("adoption-centres", "Nori", "domestic-shorthair", 24, "An affectionate cat looking for an indoor home with room to explore."),
        ]:
            animal_breed = Breed.objects.get(slug=breed)
            listing, created = Listing.objects.get_or_create(
                provider=providers[category], kind=Listing.Kind.ADOPTION, title=name,
                defaults={"description": description, "status": PublicationStatus.APPROVED},
            )
            if created:
                AdoptionListing.objects.create(
                    listing=listing, species=animal_breed.species, breed=animal_breed, age_months=age,
                    care_notes="Discuss household fit and care needs with the shelter before arranging a visit.",
                )
        self.stdout.write(self.style.SUCCESS(f"Development catalogue ready. {len(PROFILES)} fictional provider profiles."))
