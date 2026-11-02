from rest_framework.permissions import BasePermission


class IsReservationOwner(BasePermission):
    message = "Vous ne pouvez annuler que vos propres réservations."

    def has_object_permission(self, request, view, obj):
        return obj.user_id == request.user.id
