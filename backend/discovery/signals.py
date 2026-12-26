from django.db import transaction


def remove_stored_image(sender, instance, using, **kwargs):
    file = instance.file
    transaction.on_commit(lambda: file.storage.delete(file.name), using=using, robust=True)
