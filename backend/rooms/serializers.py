from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Reservation, Room

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ("id", "username", "password")
        read_only_fields = ("id",)

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class RoomSerializer(serializers.ModelSerializer):
    class Meta:
        model = Room
        fields = ("id", "name", "capacity")


class ReservationSerializer(serializers.ModelSerializer):
    room_name = serializers.CharField(source="room.name", read_only=True)
    user = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Reservation
        fields = ("id", "room", "room_name", "user", "start", "end")
        read_only_fields = ("id", "user")

    def validate(self, attrs):
        start = attrs["start"]
        end = attrs["end"]
        if end <= start:
            raise serializers.ValidationError(
                {"end": "La fin doit être postérieure au début."}
            )

        overlaps = Reservation.objects.filter(
            room=attrs["room"],
            start__lt=end,
            end__gt=start,
        )
        if overlaps.exists():
            raise serializers.ValidationError(
                {"non_field_errors": ["Cette salle est déjà réservée sur ce créneau."]}
            )
        return attrs
