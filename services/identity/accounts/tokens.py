from datetime import datetime, timezone

import jwt
from cryptography.hazmat.primitives import serialization
from django.conf import settings


def _private_key():
    if not settings.JWT_PRIVATE_KEY:
        raise RuntimeError("Set the JWT_PRIVATE_KEY environment variable.")
    return serialization.load_pem_private_key(settings.JWT_PRIVATE_KEY.encode(), password=None)


def issue_token(user):
    """Sign a JWT that the other services verify with the public key alone."""
    membership = user.membership
    organization = membership.organization
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user.pk),
        "username": user.get_username(),
        "org": organization.pk,
        "org_name": organization.name,
        "plan": organization.plan,
        "role": membership.role,
        "iss": settings.JWT_ISSUER,
        "iat": now,
        "exp": now + settings.JWT_LIFETIME,
    }
    return jwt.encode(claims, _private_key(), algorithm="RS256")


def decode_token(token):
    return jwt.decode(
        token,
        _private_key().public_key(),
        algorithms=["RS256"],
        issuer=settings.JWT_ISSUER,
        options={"require": ["sub", "org", "role", "exp"]},
    )
