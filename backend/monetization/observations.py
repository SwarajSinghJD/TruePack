from django.utils import timezone

from discovery.models import Breed, City, Locality, ProviderCategory
from discovery.queries import member_organizations, visible_providers

from .events import record_event, visitor_for
from .models import AnalyticsEvent


Kind = AnalyticsEvent.Kind


def record_observation(request, values):
    if request.user.is_authenticated and request.user.is_staff:
        return
    visitor = visitor_for(request)
    now = timezone.now()
    if values["kind"] == Kind.SEARCH:
        _record_search(values, visitor, now)
        return
    providers = visible_providers().filter(pk__in=values["providers"])
    if request.user.is_authenticated:
        providers = providers.exclude(organization_id__in=member_organizations(request.user))
    ids = tuple(sorted(providers.values_list("pk", flat=True)))
    bucket = int(now.timestamp()) // 1800
    kind = Kind(values["kind"])
    if kind == Kind.COMPARE:
        if len(ids) >= 2:
            record_event(kind, identity=(visitor.actor, bucket, ids), visitor=visitor, at=now)
        return
    for provider_id in ids:
        record_event(
            kind, identity=(visitor.actor, bucket, provider_id), visitor=visitor, at=now, provider_id=provider_id,
        )


def _record_search(values, visitor, now):
    category = ProviderCategory.objects.only("pk").filter(slug=values["category"]).first() if "category" in values else None
    breed = Breed.objects.only("pk").filter(slug=values["breed"]).first() if "breed" in values else None
    city = City.objects.only("pk").filter(slug=values["city"]).first() if "city" in values else None
    locality = Locality.objects.only("pk").filter(city=city, slug=values["locality"]).first() if city and "locality" in values else None
    source = values["source"]
    category_id = category.pk if category else None
    breed_id = breed.pk if breed else None
    city_id = city.pk if city else None
    locality_id = locality.pk if locality else None
    common = {"visitor": visitor, "at": now, "source": source}
    key = (visitor.actor, int(now.timestamp()) // 300, source)
    record_event(
        Kind.SEARCH, identity=(*key, category_id, breed_id, city_id, locality_id),
        category_id=category_id, breed_id=breed_id, city_id=city_id, locality_id=locality_id, **common,
    )
    if breed:
        record_event(Kind.BREED, identity=(*key, breed_id), breed_id=breed_id, **common)
    if category:
        record_event(Kind.CATEGORY, identity=(*key, category_id), category_id=category_id, **common)
    if city:
        record_event(Kind.LOCATION, identity=(*key, city_id, locality_id), city_id=city_id, locality_id=locality_id, **common)
