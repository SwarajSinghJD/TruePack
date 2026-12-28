from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import serializers


def normalize_photo(upload, *, field="image", edge=1600, quality=85):
    if upload.size > 5 * 1024 * 1024:
        raise serializers.ValidationError({field: "Choose an image under 5 MB."})
    try:
        with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > 16_000_000 or getattr(image, "is_animated", False):
                raise serializers.ValidationError({field: "Choose a still image up to 16 megapixels."})
            oriented = ImageOps.exif_transpose(image)
            oriented.thumbnail((edge, edge))
            output = BytesIO()
            oriented.convert("RGB").save(output, format="WEBP", quality=quality, exif=b"", icc_profile=b"", xmp=b"")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise serializers.ValidationError({field: "Upload a valid JPEG, PNG or WebP image."}) from exc
    return output.getvalue()
