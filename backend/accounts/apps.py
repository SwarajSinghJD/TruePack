from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "accounts"

    def ready(self):
        from django.db.models.signals import post_migrate

        from .roles import provision_groups

        post_migrate.connect(provision_groups, sender=self, dispatch_uid="accounts.provision_groups")
