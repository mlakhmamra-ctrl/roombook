from django.contrib import admin
from django.urls import path

from accounts.views import HealthView, LoginView, MemberListCreateView, MeView, RegisterView

admin.site.site_header = "Administration RoomBook · Identité"
admin.site.site_title = "RoomBook"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/auth/register/", RegisterView.as_view(), name="register"),
    path("api/auth/login/", LoginView.as_view(), name="login"),
    path("api/auth/me/", MeView.as_view(), name="me"),
    path("api/users/", MemberListCreateView.as_view(), name="members"),
]
