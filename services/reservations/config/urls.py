from django.urls import path

from bookings.views import DashboardView, HealthView, ReservationDestroyView, ReservationListCreateView

urlpatterns = [
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/reservations/", ReservationListCreateView.as_view(), name="reservation-list"),
    path("api/reservations/<int:pk>/", ReservationDestroyView.as_view(), name="reservation-delete"),
    path("api/dashboard/", DashboardView.as_view(), name="dashboard"),
]
