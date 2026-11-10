import jwt
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .tokens import decode_token

User = get_user_model()


class JWTAuthentication(BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header or header[0].lower() != self.keyword.lower().encode():
            return None
        if len(header) != 2:
            raise AuthenticationFailed("En-tête Authorization invalide.")

        try:
            claims = decode_token(header[1].decode())
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationFailed("Session expirée, reconnectez-vous.") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthenticationFailed("Jeton invalide.") from exc

        user = (
            User.objects.select_related("membership__organization")
            .filter(pk=claims["sub"], is_active=True)
            .first()
        )
        if user is None or not hasattr(user, "membership"):
            raise AuthenticationFailed("Utilisateur introuvable.")
        return user, claims

    def authenticate_header(self, request):
        return self.keyword
