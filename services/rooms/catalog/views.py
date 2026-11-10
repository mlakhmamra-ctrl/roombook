from django.http import JsonResponse
from rest_framework import permissions, viewsets
from rest_framework.views import APIView

from .models import Room
from .permissions import IsAdminOrReadOnly
from .serializers import RoomSerializer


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
        serializer.save(organization_id=self.request.user.organization_id)
