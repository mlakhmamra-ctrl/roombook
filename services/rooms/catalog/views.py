import logging

from django.http import JsonResponse
from rest_framework import permissions, viewsets
from rest_framework.views import APIView

from .models import Room
from .permissions import IsAdminOrReadOnly
from .serializers import RoomSerializer

audit = logging.getLogger("catalog.audit")


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return JsonResponse({"status": "ok", "service": "rooms"})


class RoomViewSet(viewsets.ModelViewSet):
    serializer_class = RoomSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrReadOnly]

    def get_queryset(self):
        # Each organization only ever sees its own rooms.
        return Room.objects.filter(organization_id=self.request.user.organization_id)

    def perform_create(self, serializer):
        room = serializer.save(organization_id=self.request.user.organization_id)
        audit.info("Room %s created by %s in organization %s", room.pk, self.request.user.username, room.organization_id)

    def perform_update(self, serializer):
        room = serializer.save()
        audit.info("Room %s updated by %s", room.pk, self.request.user.username)

    def perform_destroy(self, instance):
        audit.info("Room %s deleted by %s", instance.pk, self.request.user.username)
        instance.delete()
