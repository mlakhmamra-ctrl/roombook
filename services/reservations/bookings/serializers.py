from rest_framework import serializers
from rest_framework.exceptions import APIException

from .models import Reservation
from .rooms_client import RoomNotFound, RoomsServiceUnavailable, fetch_room


class RoomsServiceDown(APIException):
    status_code = 503
    default_detail = "Le service des salles est momentanément indisponible. Réessayez dans quelques instants."
    default_code = "rooms_service_unavailable"


class ReservationSerializer(serializers.ModelSerializer):
    room = serializers.IntegerField(source="room_id", min_value=1)

    class Meta:
        model = Reservation
        fields = ("id", "room", "room_name", "user_id", "username", "start", "end", "created_at")
        read_only_fields = ("id", "room_name", "user_id", "username", "created_at")

    def validate(self, attrs):
        start, end = attrs["start"], attrs["end"]
        if end <= start:
            raise serializers.ValidationError({"end": "La fin doit être postérieure au début."})

        request = self.context["request"]
        try:
            room = fetch_room(attrs["room_id"], request.headers.get("Authorization", ""))
        except RoomNotFound as exc:
            raise serializers.ValidationError({"room": "Salle introuvable dans votre organisation."}) from exc
        except RoomsServiceUnavailable as exc:
            raise RoomsServiceDown() from exc
        attrs["room_name"] = room["name"]

        overlaps = Reservation.objects.filter(
            organization_id=request.user.organization_id,
            room_id=attrs["room_id"],
            start__lt=end,
            end__gt=start,
        )
        if overlaps.exists():
            raise serializers.ValidationError(
                {"non_field_errors": ["Cette salle est déjà réservée sur ce créneau."]}
            )
        return attrs
