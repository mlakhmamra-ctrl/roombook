from dataclasses import dataclass

import jwt
from django.conf import settings
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed


@dataclass(frozen=True)
class TokenUser:
    """The caller as described by the identity service's JWT. No local user table."""

    id: int
    username: str
    organization_id: int
    role: str
    plan: str
    is_authenticated = True

    @property
    def is_admin(self):
        return self.role == "admin"


class JWTAuthentication(BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header or header[0].lower() != self.keyword.lower().encode():
            return None
        if len(header) != 2:
            raise AuthenticationFailed("En-tête Authorization invalide.")
        if not settings.JWT_PUBLIC_KEY:
            raise AuthenticationFailed("Service mal configuré : JWT_PUBLIC_KEY manquante.")

        try:
            claims = jwt.decode(
                header[1].decode(),
                settings.JWT_PUBLIC_KEY,
                algorithms=["RS256"],
                issuer=settings.JWT_ISSUER,
                options={"require": ["sub", "org", "role", "exp"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationFailed("Session expirée, reconnectez-vous.") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthenticationFailed("Jeton invalide.") from exc

        user = TokenUser(
            id=int(claims["sub"]),
            username=claims.get("username", ""),
            organization_id=int(claims["org"]),
            role=claims["role"],
            plan=claims.get("plan", "starter"),
        )
        return user, claims

    def authenticate_header(self, request):
        return self.keyword
