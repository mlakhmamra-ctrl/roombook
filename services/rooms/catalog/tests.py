from datetime import datetime, timedelta, timezone

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Room

_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PUBLIC_PEM = _key.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo,
).decode()


def make_token(user_id=1, org=1, role="admin", plan="starter", key=_key, expires_in=3600):
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "username": f"user{user_id}",
        "org": org,
        "role": role,
        "plan": plan,
        "iss": "roombook-identity",
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    return jwt.encode(claims, key, algorithm="RS256")


@override_settings(JWT_PUBLIC_KEY=PUBLIC_PEM, STARTER_ROOM_LIMIT=2)
class RoomApiTests(APITestCase):
    url = "/api/rooms/"

    def use(self, **claims):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(**claims)}")

    def test_admin_creates_room_in_own_organization(self):
        self.use(org=7)

        response = self.client.post(self.url, {"name": "Salle A", "capacity": 8}, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Room.objects.get().organization_id, 7)

    def test_member_cannot_create_room(self):
        self.use(role="member")

        response = self.client.post(self.url, {"name": "Salle A", "capacity": 8}, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_lists_only_own_organization_rooms(self):
        Room.objects.create(organization_id=1, name="Salle A", capacity=8)
        Room.objects.create(organization_id=2, name="Autre org", capacity=4)
        self.use(org=1, role="member")

        response = self.client.get(self.url)

        self.assertEqual([room["name"] for room in response.data], ["Salle A"])

    def test_room_of_other_organization_is_not_found(self):
        room = Room.objects.create(organization_id=2, name="Autre org", capacity=4)
        self.use(org=1)

        response = self.client.get(f"{self.url}{room.pk}/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_duplicate_name_is_refused(self):
        Room.objects.create(organization_id=1, name="Salle A", capacity=8)
        self.use(org=1)

        response = self.client.post(self.url, {"name": "salle a", "capacity": 4}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_starter_plan_room_limit(self):
        Room.objects.create(organization_id=1, name="Salle A", capacity=8)
        Room.objects.create(organization_id=1, name="Salle B", capacity=8)
        self.use(org=1, plan="starter")

        response = self.client.post(self.url, {"name": "Salle C", "capacity": 4}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("plan Starter", str(response.data))

    def test_pro_plan_has_no_room_limit(self):
        Room.objects.create(organization_id=1, name="Salle A", capacity=8)
        Room.objects.create(organization_id=1, name="Salle B", capacity=8)
        self.use(org=1, plan="pro")

        response = self.client.post(self.url, {"name": "Salle C", "capacity": 4}, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_requires_token(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_rejects_token_signed_by_another_key(self):
        other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.use(key=other_key)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_rejects_expired_token(self):
        self.use(expires_in=-10)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn("expirée", str(response.data))

    def test_health_endpoint(self):
        self.client.credentials()

        response = self.client.get("/api/health/")

        self.assertEqual(response.json(), {"status": "ok", "service": "rooms"})
