from collections import defaultdict
from datetime import timedelta

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from . import events
from .models import Reservation
from .permissions import IsOwnerOrOrganizationAdmin
from .serializers import ReservationSerializer


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return JsonResponse({"status": "ok", "service": "reservations"})


class ReservationListCreateView(generics.ListCreateAPIView):
    serializer_class = ReservationSerializer

    def get_queryset(self):
        user = self.request.user
        reservations = Reservation.objects.filter(organization_id=user.organization_id)
        if self.request.query_params.get("scope") == "organization":
            if not user.is_admin:
                raise PermissionDenied("Seuls les administrateurs voient toutes les réservations.")
            return reservations
        return reservations.filter(user_id=user.id)

    def perform_create(self, serializer):
        user = self.request.user
        reservation = serializer.save(
            organization_id=user.organization_id,
            user_id=user.id,
            username=user.username,
        )
        transaction.on_commit(lambda: events.publish(events.RESERVATION_CREATED, reservation))


class ReservationDestroyView(generics.DestroyAPIView):
    serializer_class = ReservationSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrOrganizationAdmin]

    def get_queryset(self):
        return Reservation.objects.filter(organization_id=self.request.user.organization_id)

    def perform_destroy(self, instance):
        reservation_id = instance.pk
        instance.delete()
        instance.pk = reservation_id
        transaction.on_commit(lambda: events.publish(events.RESERVATION_CANCELLED, instance))


class DashboardView(APIView):
    """Key figures for the organization: today, the next 7 days and per room."""

    def get(self, request):
        user = request.user
        now = timezone.now()
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        week_end = now + timedelta(days=7)

        reservations = Reservation.objects.filter(organization_id=user.organization_id)
        upcoming_week = reservations.filter(end__gt=now, start__lt=week_end)

        by_room = defaultdict(lambda: {"reservations": 0, "hours": 0.0})
        for reservation in upcoming_week.only("room_id", "room_name", "start", "end"):
            stats = by_room[(reservation.room_id, reservation.room_name)]
            stats["reservations"] += 1
            stats["hours"] += (reservation.end - reservation.start).total_seconds() / 3600

        return Response(
            {
                "my_upcoming": reservations.filter(user_id=user.id, end__gt=now).count(),
                "today": reservations.filter(start__lt=day_end, end__gt=day_start).count(),
                "next_7_days": upcoming_week.count(),
                "by_room": [
                    {"room_id": room_id, "room_name": name, **stats, "hours": round(stats["hours"], 1)}
                    for (room_id, name), stats in sorted(by_room.items(), key=lambda item: item[0][1])
                ],
            }
        )
