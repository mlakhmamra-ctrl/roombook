from django.urls import include, path
from rest_framework.routers import DefaultRouter

from catalog.views import HealthView, RoomViewSet

router = DefaultRouter()
router.register("rooms", RoomViewSet, basename="room")

urlpatterns = [
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/", include(router.urls)),
]
