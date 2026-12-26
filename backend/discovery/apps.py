from django.apps import AppConfig


class DiscoveryConfig(AppConfig):
    name = "discovery"
    verbose_name = "Discovery"

    def ready(self):
        from django.db.models.signals import post_delete

        from .models import GalleryImage
        from .signals import remove_stored_image

        post_delete.connect(remove_stored_image, sender=GalleryImage, dispatch_uid="discovery.remove_stored_image")
