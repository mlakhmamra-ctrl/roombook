from django.urls import path

from .views import ReservationDestroyView, ReservationListCreateView, RoomListView

urlpatterns = [
    path("rooms/", RoomListView.as_view(), name="room-list"),
    path("reservations/", ReservationListCreateView.as_view(), name="reservation-list"),
    path(
        "reservations/<int:pk>/",
        ReservationDestroyView.as_view(),
        name="reservation-delete",
    ),
]
