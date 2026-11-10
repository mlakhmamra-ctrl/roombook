from datetime import datetime, timedelta, timezone as dt_timezone
from unittest import mock

import jwt
import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from . import events
from .models import Reservation
from .rooms_client import RoomNotFound, RoomsServiceUnavailable, fetch_room

_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PUBLIC_PEM = _key.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo,
).decode()


def make_token(user_id=1, org=1, role="member"):
    now = datetime.now(dt_timezone.utc)
    claims = {
        "sub": str(user_id),
        "username": f"user{user_id}",
        "org": org,
        "role": role,
        "plan": "starter",
        "iss": "roombook-identity",
        "iat": now,
        "exp": now + timedelta(hours=1),
    }
    return jwt.encode(claims, _key, algorithm="RS256")


ROOM = {"id": 5, "name": "Salle A", "capacity": 8, "equipment": ""}


@override_settings(JWT_PUBLIC_KEY=PUBLIC_PEM)
@mock.patch("bookings.events.publish")
@mock.patch("bookings.serializers.fetch_room", return_value=ROOM)
class ReservationApiTests(APITestCase):
    url = "/api/reservations/"

    def setUp(self):
        self.start = timezone.now() + timedelta(days=1)
        self.use(user_id=1)

    def use(self, **claims):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_token(**claims)}")

    def payload(self, start=None, end=None, room=5):
        start = start or self.start
        return {
            "room": room,
            "start": start.isoformat(),
            "end": (end or start + timedelta(hours=1)).isoformat(),
        }

    def existing(self, user_id=1, org=1, start=None):
        start = start or self.start
        return Reservation.objects.create(
            organization_id=org,
            room_id=5,
            room_name="Salle A",
            user_id=user_id,
            username=f"user{user_id}",
            start=start,
            end=start + timedelta(hours=1),
        )

    def test_creates_valid_reservation_and_publishes_event(self, fetch_room_mock, publish_mock):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(self.url, self.payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        reservation = Reservation.objects.get()
        self.assertEqual((reservation.user_id, reservation.organization_id), (1, 1))
        self.assertEqual(reservation.room_name, "Salle A")
        publish_mock.assert_called_once_with(events.RESERVATION_CREATED, reservation)

    def test_forwards_caller_token_to_rooms_service(self, fetch_room_mock, publish_mock):
        self.client.post(self.url, self.payload(), format="json")

        room_id, authorization = fetch_room_mock.call_args.args
        self.assertEqual(room_id, 5)
        self.assertTrue(authorization.startswith("Bearer "))

    def test_rejects_overlapping_reservation(self, fetch_room_mock, publish_mock):
        self.existing(user_id=2)

        response = self.client.post(
            self.url,
            self.payload(self.start + timedelta(minutes=30), self.start + timedelta(hours=2)),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("déjà réservée", str(response.data))

    def test_same_slot_in_other_organization_is_allowed(self, fetch_room_mock, publish_mock):
        self.existing(org=2)

        response = self.client.post(self.url, self.payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_rejects_end_before_start(self, fetch_room_mock, publish_mock):
        response = self.client.post(
            self.url,
            self.payload(self.start, self.start - timedelta(minutes=1)),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("postérieure", str(response.data))

    def test_unknown_room_is_refused(self, fetch_room_mock, publish_mock):
        fetch_room_mock.side_effect = RoomNotFound(99)

        response = self.client.post(self.url, self.payload(room=99), format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("introuvable", str(response.data))

    def test_rooms_service_down_returns_503(self, fetch_room_mock, publish_mock):
        fetch_room_mock.side_effect = RoomsServiceUnavailable("timeout")

        response = self.client.post(self.url, self.payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertFalse(Reservation.objects.exists())

    def test_cannot_cancel_another_users_reservation(self, fetch_room_mock, publish_mock):
        reservation = self.existing(user_id=2)

        response = self.client.delete(f"{self.url}{reservation.pk}/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Reservation.objects.filter(pk=reservation.pk).exists())

    def test_admin_can_cancel_any_reservation_of_organization(self, fetch_room_mock, publish_mock):
        reservation = self.existing(user_id=2)
        self.use(user_id=1, role="admin")

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(f"{self.url}{reservation.pk}/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        event_type, cancelled = publish_mock.call_args.args
        self.assertEqual((event_type, cancelled.pk), (events.RESERVATION_CANCELLED, reservation.pk))

    def test_reservation_of_other_organization_is_not_found(self, fetch_room_mock, publish_mock):
        reservation = self.existing(org=2)
        self.use(user_id=1, role="admin")

        response = self.client.delete(f"{self.url}{reservation.pk}/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_list_shows_own_reservations_only(self, fetch_room_mock, publish_mock):
        self.existing(user_id=1)
        self.existing(user_id=2, start=self.start + timedelta(hours=3))

        response = self.client.get(self.url)

        self.assertEqual([item["user_id"] for item in response.data], [1])

    def test_organization_scope_is_admin_only(self, fetch_room_mock, publish_mock):
        response = self.client.get(self.url, {"scope": "organization"})

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_requires_token(self, fetch_room_mock, publish_mock):
        self.client.credentials()

        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.post(self.url, self.payload(), format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_dashboard_counts(self, fetch_room_mock, publish_mock):
        self.existing(user_id=1)
        self.existing(user_id=2, start=self.start + timedelta(hours=3))
        self.existing(org=2)

        data = self.client.get("/api/dashboard/").json()

        self.assertEqual(data["my_upcoming"], 1)
        self.assertEqual(data["next_7_days"], 2)
        self.assertEqual(data["by_room"], [{"room_id": 5, "room_name": "Salle A", "reservations": 2, "hours": 2.0}])

    def test_health_endpoint(self, fetch_room_mock, publish_mock):
        self.client.credentials()

        response = self.client.get("/api/health/")

        self.assertEqual(response.json(), {"status": "ok", "service": "reservations"})


@override_settings(ROOMS_SERVICE_URL="http://rooms.test", ROOMS_SERVICE_RETRIES=3)
@mock.patch("bookings.rooms_client.time.sleep")
@mock.patch("bookings.rooms_client.requests.get")
class RoomsClientTests(SimpleTestCase):
    @staticmethod
    def response(status_code, body=None):
        return mock.Mock(status_code=status_code, json=mock.Mock(return_value=body))

    def test_returns_room(self, get_mock, sleep_mock):
        get_mock.return_value = self.response(200, ROOM)

        self.assertEqual(fetch_room(5, "Bearer t"), ROOM)
        self.assertEqual(get_mock.call_args.args[0], "http://rooms.test/api/rooms/5/")
        self.assertEqual(get_mock.call_args.kwargs["headers"]["Authorization"], "Bearer t")

    def test_retries_then_succeeds(self, get_mock, sleep_mock):
        get_mock.side_effect = [requests.ConnectionError("down"), self.response(503), self.response(200, ROOM)]

        self.assertEqual(fetch_room(5, "Bearer t"), ROOM)
        self.assertEqual(get_mock.call_count, 3)
        self.assertEqual(sleep_mock.call_count, 2)

    def test_gives_up_after_retries(self, get_mock, sleep_mock):
        get_mock.side_effect = requests.Timeout("slow")

        with self.assertRaises(RoomsServiceUnavailable):
            fetch_room(5, "Bearer t")
        self.assertEqual(get_mock.call_count, 3)

    def test_not_found_is_not_retried(self, get_mock, sleep_mock):
        get_mock.return_value = self.response(404)

        with self.assertRaises(RoomNotFound):
            fetch_room(5, "Bearer t")
        self.assertEqual(get_mock.call_count, 1)


class EventTests(SimpleTestCase):
    def reservation(self):
        start = datetime(2026, 11, 20, 9, tzinfo=dt_timezone.utc)
        return Reservation(
            pk=12, organization_id=1, room_id=5, room_name="Salle A",
            user_id=3, username="alice", start=start, end=start + timedelta(hours=1),
        )

    def test_event_payload(self):
        event = events.build_event(events.RESERVATION_CREATED, self.reservation())

        self.assertEqual(event["type"], "reservation.created")
        self.assertEqual(event["reservation_id"], 12)
        self.assertEqual(event["start"], "2026-11-20T09:00:00+00:00")

    @override_settings(EVENTS_CONNECTION_STRING="")
    def test_without_queue_event_is_only_logged(self):
        self.assertFalse(events.publish(events.RESERVATION_CREATED, self.reservation()))

    @override_settings(EVENTS_CONNECTION_STRING="UseDevelopmentStorage=true", EVENTS_QUEUE_NAME="q")
    def test_queue_failure_does_not_raise(self):
        with mock.patch("azure.storage.queue.QueueClient.from_connection_string", side_effect=RuntimeError):
            self.assertFalse(events.publish(events.RESERVATION_CREATED, self.reservation()))
