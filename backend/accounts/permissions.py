from rest_framework.permissions import BasePermission


class IsProfileOwner(BasePermission):
    def has_object_permission(self, request, view, account):
        return request.user.pk == account.pk


class CanModerate(BasePermission):
    def has_permission(self, request, view):
        return request.user.has_perm("accounts.access_moderation")


class CanAdminister(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_staff and request.user.has_perm("accounts.view_user")
