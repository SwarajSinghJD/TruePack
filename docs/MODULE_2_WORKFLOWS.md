# Module 2 workflows and debugging

## Walk through the product

1. Run the servers and optional `seed_discovery` command from the [README](../README.md). In **Discover**, choose Breeders and Golden Retriever. Select both example breeders, then use **Compare** in the navigation. The comparison labels practices and screening as provider-reported.
2. Register and sign in. Save a provider from its profile and reopen it from **Dashboard → Saved providers**. Use **Adopt** to explore the animals and their shelter profiles.
3. Use a separate account for a business. Open **For businesses**, create a profile with public contact details, add a photo, and submit it. In Django Admin, open **Discovery → Provider profiles**, inspect the item and photo, then select **Approve selected pending items**. To delegate these actions, grant a staff account the corresponding Discovery view and change permissions.
4. Add a listing as the provider. Use a shelter, adoption centre, or welfare profile to create an adoption listing. Add its animal details and photo. Submit it and approve it from **Discovery → Listings**. Edits to approved content return it to draft. Adoption availability can be updated separately while keeping the current publication state.
5. Sign in as the consumer and inquire from the provider or listing. As the business, open **Inquiry inbox**, respond and change the status. Reopen the consumer inquiry to see the messages and status events. Open inquiries are unique per sender and target until closed. The API limits attempts and payloads.

The breeder exercise uses the local development preview. Public breeder discovery follows the [commercial launch requirements](BREEDER_LAUNCH_REQUIREMENTS.md).

## Inspect the API and database

- In Swagger, start with `GET /api/v1/discovery/catalog/`. Then try the provider endpoint with `category=breeders&breed=golden-retriever&city=pune`. Inspect the pagination envelope and change the sort. Compare the public list with `GET /api/v1/discovery/business/providers/` while signed in.
- Follow a write in browser DevTools. Check that the client fetches a CSRF token and uses the session cookie. During a gallery upload, find the multipart request and resulting protected image URL. Try a draft image URL in another browser session where you are signed out.
- Inspect the [ER diagram](MODULE_2_DATA_MODEL.md) and generated migrations. In the Django shell, try the ORM query below. A foreign key joins a provider to a locality and category. A locality belongs to one city. The explicit provider–breed join resolves the many-to-many relationship.

```python
from discovery.models import ProviderProfile

profiles = ProviderProfile.objects.filter(
    status="approved", category__slug="breeders", locality__city__slug="pune",
    breeds__slug="golden-retriever",
).select_related("category", "locality__city").prefetch_related("breeds", "images")

print(profiles.query.sql_with_params())
print(profiles.explain(analyze=True, buffers=True))
```

This is the SQL equivalent for the filtered provider IDs. Run it in DBeaver on the development connection and look at the join order in the query plan.

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT p.id, p.name
FROM discovery_providerprofile AS p
JOIN discovery_providercategory AS k ON k.id = p.category_id
JOIN discovery_locality AS l ON l.id = p.locality_id
JOIN discovery_city AS c ON c.id = l.city_id
JOIN discovery_providerbreed AS pb ON pb.provider_id = p.id
JOIN discovery_breed AS b ON b.id = pb.breed_id
WHERE p.status = 'approved' AND k.slug = 'breeders'
  AND c.slug = 'pune' AND b.slug = 'golden-retriever';
```

To inspect the GIN-backed search shape, use `provider_search_vector()` with `SearchQuery("golden retriever", config="simple", search_type="websearch")`. On the small development catalogue PostgreSQL can prefer a sequential scan. Inspect `pg_indexes` to confirm `provider_search_gin`, or compare the plans in a single diagnostic transaction with `SET LOCAL enable_seqscan = off`.

On the seeded local database, PostgreSQL used the publication-order index for the approved-provider query and selected the GIN index in the full-text diagnostic. Reading the two matching cards took three ORM queries for the profiles and their single-valued joins, breeds, and images.

The provider viewset applies the filter before pagination. A serializer turns records into API payloads. Try looping over `profile.breeds.all()` with and without `prefetch_related("breeds")` while counting queries in a Django shell with `CaptureQueriesContext(connection)`. Expect the unprefetched version to issue a new query per profile. `select_related` pulls single-valued foreign keys into the main SQL join. `prefetch_related` loads collections for all selected profiles in a separate query.

## Photography

The three bundled editorial photographs are illustrative, with licensing and credits on their source pages.

- Golden retriever by Marcelo Irigoyen. [Unsplash](https://unsplash.com/photos/golden-retriever-sitting-on-green-grass-during-daytime-B1fvrwQg2z0)
- Puppy portrait by Anna Dudkova. [Unsplash](https://unsplash.com/photos/woman-holding-puppy-N9Dt9bE-N7U)
- Veterinary visit by Judy Beth Morris. [Unsplash](https://unsplash.com/photos/a-white-kitten-being-examined-by-a-veterinator-5Bi6MWlWMbw)
