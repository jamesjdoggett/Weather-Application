from django.conf import settings
from django.db import models


class Preference(models.Model):
    class Unit(models.TextChoices):
        CELSIUS = "C", "Celsius"
        FAHRENHEIT = "F", "Fahrenheit"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    unit = models.CharField(max_length=1, choices=Unit, default=Unit.FAHRENHEIT)


class SavedLocation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    latitude = models.DecimalField(max_digits=8, decimal_places=5)
    longitude = models.DecimalField(max_digits=8, decimal_places=5)
    name = models.CharField(max_length=150)
    country = models.CharField(max_length=2, blank=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "latitude", "longitude"],
                name="unique_saved_coordinates",
            )
        ]
