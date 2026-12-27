from django.db import migrations
from django.utils.text import slugify


CRITERIA = {
    "breeders": [
        "Communication", "Transparency", "Documentation experience", "Observed living conditions",
        "Customer experience", "Post-acquisition support",
    ],
    "veterinary": ["Communication", "Appointment experience", "Facility experience", "Transparency"],
    "pet-shops": ["Customer service", "Product availability", "Value", "Product experience"],
    "accessories": ["Customer service", "Product availability", "Value", "Product experience"],
    "shelters": ["Communication", "Adoption guidance", "Observed facilities", "Follow-up support"],
    "adoption-centres": ["Communication", "Adoption guidance", "Process transparency", "Follow-up support"],
    "welfare": ["Communication", "Responsiveness", "Transparency", "Follow-up support"],
    "grooming": ["Communication", "Appointment experience", "Observed handling", "Value"],
    "training": ["Communication", "Session experience", "Clarity of guidance", "Follow-up support"],
    "boarding": ["Communication", "Check-in experience", "Observed facilities", "Updates during stay"],
    "pet-sitting": ["Communication", "Reliability", "Updates during care", "Value"],
}


def seed(apps, schema_editor):
    database = schema_editor.connection.alias
    categories = apps.get_model("discovery", "ProviderCategory").objects.using(database)
    criteria = apps.get_model("reputation", "RatingCriterion").objects.using(database)
    for category in categories.filter(slug__in=CRITERIA):
        for position, name in enumerate(CRITERIA[category.slug], start=1):
            criteria.get_or_create(
                category=category, slug=slugify(name), defaults={"name": name, "position": position},
            )


class Migration(migrations.Migration):
    dependencies = [("discovery", "0002_reference_catalog"), ("reputation", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
