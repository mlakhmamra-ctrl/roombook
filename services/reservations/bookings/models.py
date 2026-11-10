from django.db import models


class Reservation(models.Model):
    # Ids owned by the identity and rooms services; no foreign keys across databases.
    organization_id = models.PositiveBigIntegerField(db_index=True)
    room_id = models.PositiveBigIntegerField()
    # Copied from the rooms service when booking, so lists don't need a call per row.
    room_name = models.CharField(max_length=120)
    user_id = models.PositiveBigIntegerField()
    username = models.CharField(max_length=150)
    start = models.DateTimeField()
    end = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start"]
        indexes = [models.Index(fields=["organization_id", "room_id", "start"])]

    def __str__(self):
        return f"{self.room_name} ({self.start} – {self.end})"
