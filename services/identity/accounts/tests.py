import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Membership, Organization

User = get_user_model()

_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PRIVATE_PEM = _key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()
PUBLIC_PEM = _key.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo,
).decode()


@override_settings(JWT_PRIVATE_KEY=PRIVATE_PEM)
class IdentityApiTests(APITestCase):
    password = "secure-pass-123"

    def register(self, username="alice", organization="EIGSI"):
        return self.client.post(
            reverse("register"),
            {"username": username, "password": self.password, "organization_name": organization},
            format="json",
        )

    def authenticate(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_register_creates_organization_and_admin(self):
        response = self.register()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        membership = Membership.objects.get(user__username="alice")
        self.assertEqual(membership.role, Membership.Role.ADMIN)
        self.assertEqual(membership.organization.name, "EIGSI")
        self.assertEqual(response.data["user"]["organization"]["plan"], "starter")

    def test_token_is_verifiable_with_public_key_only(self):
        token = self.register().data["token"]

        claims = jwt.decode(token, PUBLIC_PEM, algorithms=["RS256"], issuer="roombook-identity")

        self.assertEqual(claims["username"], "alice")
        self.assertEqual(claims["role"], "admin")
        self.assertEqual(claims["org"], Organization.objects.get(name="EIGSI").pk)

    def test_register_rejects_existing_organization(self):
        self.register()

        response = self.register(username="bob", organization="eigsi")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("organization_name", response.data)

    def test_login_returns_token(self):
        self.register()

        response = self.client.post(
            reverse("login"),
            {"username": "alice", "password": self.password},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("token", response.data)

    def test_login_rejects_wrong_password(self):
        self.register()

        response = self.client.post(
            reverse("login"),
            {"username": "alice", "password": "wrong-password"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_me_requires_token(self):
        response = self.client.get(reverse("me"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_token_is_rejected(self):
        self.authenticate("not-a-jwt")

        response = self.client.get(reverse("me"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_admin_creates_member_in_own_organization(self):
        self.authenticate(self.register().data["token"])

        response = self.client.post(
            reverse("members"),
            {"username": "bob", "password": "another-pass-456"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        membership = Membership.objects.get(user__username="bob")
        self.assertEqual(membership.role, Membership.Role.MEMBER)
        self.assertEqual(membership.organization.name, "EIGSI")

    def test_member_cannot_manage_users(self):
        self.authenticate(self.register().data["token"])
        self.client.post(
            reverse("members"),
            {"username": "bob", "password": "another-pass-456"},
            format="json",
        )
        login = self.client.post(
            reverse("login"),
            {"username": "bob", "password": "another-pass-456"},
            format="json",
        )
        self.authenticate(login.data["token"])

        response = self.client.get(reverse("members"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_list_is_limited_to_own_organization(self):
        self.register(username="carol", organization="Coworking Lyon")
        self.authenticate(self.register().data["token"])

        response = self.client.get(reverse("members"))

        self.assertEqual([member["username"] for member in response.data], ["alice"])

    def test_health_endpoint(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.json(), {"status": "ok", "service": "identity"})
