from django.apps import apps as registry


GROUP_PERMISSIONS = {
    "Moderators": "access_moderation",
    "Administrators": "view_user",
}


def provision_groups(sender, using, apps=None, **kwargs):
    apps = apps or registry
    try:
        apps.get_model("accounts", "User")
    except LookupError:
        return

    group_model = apps.get_model("auth", "Group")
    permission_model = apps.get_model("auth", "Permission")

    for group_name, codename in GROUP_PERMISSIONS.items():
        permission = permission_model.objects.using(using).get(
            content_type__app_label="accounts", content_type__model="user", codename=codename
        )
        group, _ = group_model.objects.using(using).get_or_create(name=group_name)
        group.permissions.add(permission)
