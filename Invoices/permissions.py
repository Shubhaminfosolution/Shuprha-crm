from rest_framework.permissions import BasePermission


class IsInternalStaff(BasePermission):
    """Only Shuprha's internal team can touch invoices and proposals."""

    def has_permission(self, request, view):
        user = request.user
        # TEMPORARY rule: replace once we see your Users model
        return bool(user and user.is_authenticated and user.is_staff)