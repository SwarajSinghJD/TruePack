import json
from functools import lru_cache

from django.conf import settings
from django.contrib.sitemaps import Sitemap, views as sitemaps
from django.db.models import Exists, OuterRef
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.text import Truncator
from django.views.decorators.http import require_safe

from .models import ProviderCategory
from .queries import breeder_discovery_enabled, visible_providers


@lru_cache(maxsize=4)
def build_assets(manifest_path):
    try:
        entry = json.loads(manifest_path.read_text(encoding="utf-8"))["index.html"]
    except (OSError, ValueError, KeyError):
        return None, []
    return "/" + entry["file"], ["/" + name for name in entry.get("css", [])]


def category_nav():
    categories = ProviderCategory.objects.order_by("name")
    if not breeder_discovery_enabled():
        categories = categories.exclude(slug="breeders")
    return categories


def render_public_page(request, *, title, description, indexable=True, **context):
    is_indexable = indexable and settings.TRUEPACK_INDEX_PUBLIC
    script, styles = build_assets(settings.TRUEPACK_ASSET_MANIFEST)
    response = render(request, "discovery/public_page.html", {
        "page_title": title, "description": Truncator(description).chars(160),
        "canonical": f"{settings.PUBLIC_ORIGIN}{request.path}" if settings.PUBLIC_ORIGIN else "",
        "indexable": is_indexable, "script": script, "styles": styles, **context,
    })
    response["Cache-Control"] = "no-cache"
    if not is_indexable:
        response["X-Robots-Tag"] = "noindex, follow"
    return response


@require_safe
def home_page(request):
    return render_public_page(
        request, title="Discover pet services in Pune",
        description="Find shelters, veterinary care and pet services. Compare providers and browse consumer reviews.",
        categories=category_nav(),
    )


@require_safe
def category_page(request, slug):
    category = get_object_or_404(category_nav(), slug=slug)
    profiles = list(visible_providers().filter(category=category).only("name").order_by("name", "pk")[:24])
    return render_public_page(
        request, title=f"{category.name} in Pune",
        description=f"Browse {category.name.lower()} on TruePack. Compare profiles, locations and consumer reviews.",
        category=category, profiles=profiles, indexable=bool(profiles),
    )


@require_safe
def provider_page(request, pk):
    profile = get_object_or_404(visible_providers().select_related("category", "locality__city"), pk=pk)
    return render_public_page(
        request, title=f"{profile.name} in {profile.locality.city.name}",
        description=profile.description, provider=profile,
    )


class CatalogSitemap(Sitemap):
    protocol = "https"

    def items(self):
        populated = visible_providers().filter(category_id=OuterRef("pk"))
        return [reverse("public-home"), *[
            reverse("public-category", args=[slug])
            for slug in category_nav().filter(Exists(populated)).values_list("slug", flat=True)
        ]]

    def location(self, path):
        return path


class ProviderSitemap(Sitemap):
    protocol = "https"
    limit = 1000

    def items(self):
        return visible_providers().order_by("pk").values_list("pk", "updated_at")

    def location(self, provider):
        return reverse("public-provider", args=[provider[0]])

    def lastmod(self, provider):
        return provider[1]


SITEMAPS = {"catalog": CatalogSitemap, "providers": ProviderSitemap}


@require_safe
def sitemap(request, section=None):
    if not settings.TRUEPACK_INDEX_PUBLIC:
        raise Http404
    if section is None:
        return sitemaps.index(request, SITEMAPS, sitemap_url_name="public-sitemap-section")
    return sitemaps.sitemap(request, SITEMAPS, section=section)


@require_safe
def robots(request):
    if not settings.TRUEPACK_INDEX_PUBLIC:
        return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")
    return HttpResponse(
        "User-agent: *\nDisallow: /admin/\nDisallow: /api/\nDisallow: /internal/\n"
        f"Sitemap: {settings.PUBLIC_ORIGIN}{reverse('public-sitemap')}\n",
        content_type="text/plain",
    )
