from rest_framework.permissions import BasePermission

from .models import Membership


class IsOrganizationAdmin(BasePermission):
    message = "Action réservée aux administrateurs de l’organisation."

    def has_permission(self, request, view):
        membership = getattr(request.user, "membership", None)
        return membership is not None and membership.role == Membership.Role.ADMIN
