from django.db import migrations


def load_references(apps, schema_editor):
    database = schema_editor.connection.alias
    categories = apps.get_model("discovery", "ProviderCategory").objects.using(database)
    cities = apps.get_model("discovery", "City").objects.using(database)
    localities = apps.get_model("discovery", "Locality").objects.using(database)
    breeds = apps.get_model("discovery", "Breed").objects.using(database)

    for slug, name in [
        ("breeders", "Breeders"), ("shelters", "Shelters"), ("adoption-centres", "Adoption centres"),
        ("veterinary", "Veterinary care"), ("pet-shops", "Pet shops"), ("accessories", "Accessories"),
        ("grooming", "Grooming"), ("training", "Training"), ("boarding", "Boarding"),
        ("pet-sitting", "Pet sitting"), ("welfare", "Animal welfare"),
    ]:
        categories.get_or_create(slug=slug, defaults={"name": name})

    pune, _ = cities.get_or_create(slug="pune", defaults={"name": "Pune", "region": "Maharashtra"})
    for slug, name in [
        ("aundh", "Aundh"), ("baner", "Baner"), ("hadapsar", "Hadapsar"), ("kalyani-nagar", "Kalyani Nagar"),
        ("kharadi", "Kharadi"), ("kothrud", "Kothrud"), ("koregaon-park", "Koregaon Park"),
        ("shivajinagar", "Shivajinagar"), ("viman-nagar", "Viman Nagar"), ("wakad", "Wakad"),
        ("undri", "Undri"), ("other", "Other Pune locality"),
    ]:
        localities.get_or_create(slug=slug, city=pune, defaults={"name": name})

    for slug, name, species in [
        ("golden-retriever", "Golden Retriever", "dog"), ("labrador", "Labrador Retriever", "dog"),
        ("beagle", "Beagle", "dog"), ("indie-dog", "Indian Pariah Dog", "dog"),
        ("german-shepherd", "German Shepherd", "dog"), ("shih-tzu", "Shih Tzu", "dog"),
        ("poodle", "Poodle", "dog"), ("mixed-dog", "Mixed breed dog", "dog"),
        ("domestic-shorthair", "Domestic Shorthair", "cat"), ("persian", "Persian", "cat"),
        ("siamese", "Siamese", "cat"), ("mixed-cat", "Mixed breed cat", "cat"),
    ]:
        breeds.get_or_create(slug=slug, defaults={"name": name, "species": species})


class Migration(migrations.Migration):
    dependencies = [("discovery", "0001_initial")]
    operations = [migrations.RunPython(load_references, migrations.RunPython.noop)]
