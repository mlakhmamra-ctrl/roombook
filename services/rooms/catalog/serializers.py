from django.conf import settings
from rest_framework import serializers

from .models import Room


class RoomSerializer(serializers.ModelSerializer):
    class Meta:
        model = Room
        fields = ("id", "name", "capacity", "equipment")

    def validate_name(self, value):
        user = self.context["request"].user
        rooms = Room.objects.filter(organization_id=user.organization_id, name__iexact=value)
        if self.instance is not None:
            rooms = rooms.exclude(pk=self.instance.pk)
        if rooms.exists():
            raise serializers.ValidationError("Une salle porte déjà ce nom.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        if self.instance is None and user.plan == "starter":
            limit = settings.STARTER_ROOM_LIMIT
            if Room.objects.filter(organization_id=user.organization_id).count() >= limit:
                raise serializers.ValidationError(
                    f"Le plan Starter est limité à {limit} salles. Passez au plan Pro pour en ajouter."
                )
        return attrs
