from os.path import abspath

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateEvidenceStorage(FileSystemStorage):
    def __init__(self):
        super().__init__(file_permissions_mode=0o600, directory_permissions_mode=0o700)

    @property
    def location(self):
        return abspath(settings.PETSTOP_PRIVATE_MEDIA_ROOT)

    def url(self, name):
        raise ValueError("Evidence is served only through an authorized download.")
