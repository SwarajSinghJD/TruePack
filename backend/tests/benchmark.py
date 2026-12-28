from statistics import median
from time import perf_counter

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from discovery.models import Organization, ProviderProfile
from monetization.models import PromotionCampaign, PromotionPlacement
from reputation.models import Review
from tests.test_discovery import provider, session, user


@pytest.mark.django_db
def test_benchmark():
    owner = user("benchmark-owner")
    base = provider("Golden care benchmark", owner=owner)
    orgs = Organization.objects.bulk_create([Organization(name=f"Fixture {i}") for i in range(300)])
    profiles = ProviderProfile.objects.bulk_create([
        ProviderProfile(organization=org, category=base.category, locality=base.locality, name=org.name,
                        description="Golden retriever preventive care." if i % 10 == 0 else "Routine veterinary care.",
                        status="approved")
        for i, org in enumerate(orgs)
    ])
    authors = [user(f"bench-review-{i}") for i in range(10)]
    now = timezone.now()
    Review.objects.bulk_create([
        Review(provider=p, category=base.category, author=a, rating=3 + i % 3,
               body="Benchmark synthetic review.", experienced_on=now.date(),
               status="published" if (p.pk + i) % 2 else "pending",
               published_at=now if (p.pk + i) % 2 else None)
        for p in profiles for i, a in enumerate(authors)
    ])
    all_campaigns = [
        PromotionCampaign.objects.create(provider=p, name="Benchmark simulation", starts_at=now,
                                         ends_at=now.replace(year=now.year + 1), impression_allocation=100, status="active")
        for p in profiles[:40]
    ]
    PromotionPlacement.objects.bulk_create([PromotionPlacement(campaign=c, surface="home") for c in all_campaigns])
    browser = APIClient()
    business = session(owner)
    print(f"PostgreSQL {connection.pg_version}")
    for name, client, url in [
        ("directory", browser, "/api/v1/discovery/providers/"),
        ("ranked search", browser, "/api/v1/discovery/providers/?q=golden+retriever&sort=top_rated"),
        ("reviews", browser, f"/api/v1/reputation/providers/{profiles[0].pk}/reviews/"),
        ("sponsored home", browser, "/api/v1/monetization/sponsored/?surface=home"),
        ("own provider metrics", business, f"/api/v1/monetization/providers/{base.pk}/metrics/"),
    ]:
        response = client.get(url)
        assert response.status_code == 200, (url, response.status_code)
        timings = []
        first_queries = []
        for _ in range(9):
            start = perf_counter()
            with CaptureQueriesContext(connection) as queries:
                client.get(url)
            timings.append((perf_counter() - start) * 1000)
            if not first_queries:
                first_queries = queries.captured_queries
        print(f"{name}: {len(first_queries)} queries, median {median(timings):.1f}ms")
        if name == "ranked search":
            with connection.cursor() as cursor:
                cursor.execute("EXPLAIN (ANALYZE, BUFFERS, SUMMARY OFF) " + first_queries[1]["sql"])
                print("\n".join(row[0] for row in cursor.fetchall()))
