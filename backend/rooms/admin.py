from django.contrib import admin

from .models import Reservation, Room

admin.site.site_header = "Administration RoomBook"
admin.site.site_title = "RoomBook"


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("name", "capacity")
    search_fields = ("name",)


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("room", "user", "start", "end")
    list_filter = ("room",)
    search_fields = ("room__name", "user__username")
