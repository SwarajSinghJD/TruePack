from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from django.db import transaction
from django.http import Http404, HttpResponse
from drf_spectacular.utils import OpenApiTypes, extend_schema
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from .models import GalleryImage, PublicationStatus
from .queries import member_organizations


def store_image(parent, field, upload, alt):
    images = parent.images
    if images.count() >= 6:
        raise serializers.ValidationError({"image": "Upload up to six photos."})
    if upload.size > 5 * 1024 * 1024:
        raise serializers.ValidationError({"image": "Choose a photo under 5 MB."})
    try:
        with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > 16_000_000 or getattr(image, "is_animated", False):
                raise serializers.ValidationError({"image": "Choose a still photo up to 16 megapixels."})
            oriented = ImageOps.exif_transpose(image)
            oriented.thumbnail((1600, 1600))
            output = BytesIO()
            oriented.convert("RGB").save(output, format="WEBP", quality=85)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise serializers.ValidationError({"image": "Upload a valid JPEG, PNG or WebP photo."}) from exc
    photo = GalleryImage(**{field: parent}, alt=alt)
    photo.file.save(f"{uuid4().hex}.webp", ContentFile(output.getvalue()), save=False)
    try:
        with transaction.atomic():
            photo.save()
    except Exception:
        photo.file.delete(save=False)
        raise
    return photo


class ImageView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={(200, "image/webp"): OpenApiTypes.BINARY})
    def get(self, request, pk: int):
        photo = generics.get_object_or_404(
            GalleryImage.objects.select_related("provider", "listing__provider"), pk=pk,
        )
        profile = photo.provider if photo.provider_id else photo.listing.provider
        public = profile.status == PublicationStatus.APPROVED and (
            photo.listing_id is None or photo.listing.status == PublicationStatus.APPROVED
        )
        view_permission = "discovery.view_listing" if photo.listing_id else "discovery.view_providerprofile"
        if not public and not (
            request.user.is_authenticated
            and (
                (request.user.is_staff and request.user.has_perm(view_permission))
                or member_organizations(request.user).filter(organization_id=profile.organization_id).exists()
            )
        ):
            raise Http404
        try:
            # Images are bounded at upload. Close the local file before sending the response.
            with photo.file.open("rb") as stored:
                response = HttpResponse(stored.read(), content_type="image/webp")
        except FileNotFoundError as exc:
            raise Http404 from exc
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
