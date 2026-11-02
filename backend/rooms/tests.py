from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Reservation, Room

User = get_user_model()


class ReservationApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="secure-pass-123")
        self.token = Token.objects.create(user=self.user)
        self.room = Room.objects.create(name="Salle A", capacity=8)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        self.start = timezone.now() + timedelta(days=1)
        self.url = reverse("reservation-list")

    def reservation_data(self, start=None, end=None):
        return {
            "room": self.room.pk,
            "start": (start or self.start).isoformat(),
            "end": (end or self.start + timedelta(hours=1)).isoformat(),
        }

    def test_creates_valid_reservation(self):
        response = self.client.post(self.url, self.reservation_data(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Reservation.objects.count(), 1)
        self.assertEqual(Reservation.objects.get().user, self.user)

    def test_rejects_overlapping_reservation(self):
        Reservation.objects.create(
            room=self.room,
            user=self.user,
            start=self.start,
            end=self.start + timedelta(hours=1),
        )

        response = self.client.post(
            self.url,
            self.reservation_data(
                self.start + timedelta(minutes=30),
                self.start + timedelta(hours=2),
            ),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("déjà réservée", str(response.data))

    def test_rejects_end_before_start(self):
        response = self.client.post(
            self.url,
            self.reservation_data(self.start, self.start - timedelta(minutes=1)),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("postérieure", str(response.data))

    def test_cannot_cancel_another_users_reservation(self):
        other_user = User.objects.create_user(
            username="bob",
            password="secure-pass-456",
        )
        reservation = Reservation.objects.create(
            room=self.room,
            user=other_user,
            start=self.start,
            end=self.start + timedelta(hours=1),
        )

        response = self.client.delete(
            reverse("reservation-delete", args=[reservation.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Reservation.objects.filter(pk=reservation.pk).exists())

    def test_reservations_require_token(self):
        self.client.credentials()

        list_response = self.client.get(self.url)
        create_response = self.client.post(
            self.url,
            self.reservation_data(),
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(create_response.status_code, status.HTTP_401_UNAUTHORIZED)


class AccountAndHealthApiTests(APITestCase):
    def test_registration_returns_token(self):
        response = self.client.post(
            reverse("register"),
            {"username": "new-user", "password": "secure-pass-789"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("token", response.data)

    def test_health_endpoint(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {"status": "ok"})
