from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdminOrReadOnly(BasePermission):
    message = "Seuls les administrateurs de l’organisation peuvent modifier les salles."

    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or request.user.is_admin
