from django.core.validators import MinValueValidator
from django.db import models


class Room(models.Model):
    # Organization id from the identity service; no foreign key across databases.
    organization_id = models.PositiveBigIntegerField(db_index=True)
    name = models.CharField(max_length=120)
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    equipment = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["organization_id", "name"], name="unique_room_name_per_org"),
        ]

    def __str__(self):
        return self.name
