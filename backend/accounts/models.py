from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    city = models.CharField(max_length=100, blank=True)

    class Meta(AbstractUser.Meta):
        permissions = [("access_moderation", "Can access moderation tools")]
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                condition=~models.Q(email=""),
                name="accounts_user_unique_email",
            )
        ]
