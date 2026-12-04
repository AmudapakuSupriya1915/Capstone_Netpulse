import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models, transaction
from django.utils.text import slugify

LOCATION_CODES = {
    "chennai": "chn",
    "bangalore": "bgl",
    "banglore": "bgl",
    "bengaluru": "bgl",
    "mumbai": "mmb",
    "hyderabad": "hyd",
    "coimbatore": "cbe",
}


def location_code(location):
    location_key = slugify(location)
    code = LOCATION_CODES.get(location_key) or re.sub(r"[^a-z]", "", location_key)[:3]
    if len(code) != 3:
        raise ValidationError(
            {"location": "Location must contain at least three letters."}
        )
    return code


class Device(models.Model):
    class DeviceType(models.TextChoices):
        ROUTER = "Router", "Router"
        SWITCH = "Switch", "Switch"
        SERVER = "Server", "Server"

    class Status(models.TextChoices):
        ONLINE = "Online", "Online"
        OFFLINE = "Offline", "Offline"

    device_id = models.CharField(
        max_length=20,
        unique=True,
        validators=[
            RegexValidator(
                r"\A[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\Z",
                "Use letters and numbers separated by single hyphens.",
            )
        ],
    )
    device_name = models.CharField(max_length=100)
    device_type = models.CharField(max_length=10, choices=DeviceType.choices)
    ip_address = models.GenericIPAddressField(unique=True, protocol="IPv4")
    status = models.CharField(
        max_length=7, choices=Status.choices, default=Status.ONLINE
    )
    location = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["device_id"]

    def __str__(self):
        return f"{self.device_id} - {self.device_name}"

    def clean(self):
        super().clean()
        previous_id = (
            Device.objects.filter(pk=self.pk)
            .values_list("device_id", flat=True)
            .first()
            if self.pk
            else None
        )
        id_changed = self._state.adding or self.device_id != previous_id
        structured_id = re.fullmatch(
            r"[A-Z]{3}-(?:RTR|SW|SRV)-[0-9]{1,12}", self.device_id or "", re.IGNORECASE
        )
        if (
            self.device_id
            and not getattr(self, "_allow_legacy_id", False)
            and (id_changed or structured_id)
        ):
            if id_changed:
                self.device_id = self.device_id.upper()
            normalized_id = self.device_id.upper()
            if not re.fullmatch(r"[A-Z]{3}-(?:RTR|SW|SRV)-[0-9]{1,12}", normalized_id):
                raise ValidationError(
                    {"device_id": "Use LOCATION-TYPE-NUMBER, such as CHN-RTR-101."}
                )
            type_codes = {"Router": "RTR", "Switch": "SW", "Server": "SRV"}
            if self.location and self.device_type in type_codes:
                expected_prefix = f"{location_code(self.location).upper()}-{type_codes[self.device_type]}-"
                if not normalized_id.startswith(expected_prefix):
                    raise ValidationError(
                        {
                            "device_id": f"Device ID must start with {expected_prefix} for this location and type."
                        }
                    )
            if (
                id_changed
                and Device.objects.filter(device_id__iexact=self.device_id)
                .exclude(pk=self.pk)
                .exists()
            ):
                raise ValidationError({"device_id": "Device ID already exists."})

    def save(self, *args, **kwargs):
        with transaction.atomic():
            previous = None
            if self.pk:
                previous = (
                    Device.objects.select_for_update()
                    .filter(pk=self.pk)
                    .values("status", "device_id")
                    .first()
                )
            super().save(*args, **kwargs)
            update_fields = kwargs.get("update_fields")
            if (
                previous
                and previous["device_id"] != self.device_id
                and (update_fields is None or "device_id" in update_fields)
            ):
                Alert.objects.filter(device_id=previous["device_id"]).update(
                    device_id=self.device_id
                )
            if (
                previous
                and previous["status"] == self.Status.ONLINE
                and self.status == self.Status.OFFLINE
                and (update_fields is None or "status" in update_fields)
            ):
                Alert.objects.create(
                    device_id=self.device_id,
                    message=f"Device {self.device_id} went offline.",
                )


class Alert(models.Model):
    device_id = models.CharField(max_length=20, db_index=True)
    message = models.CharField(max_length=200)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp", "-id"]


class AdminBootstrap(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)


class EditAccessRequest(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    status = models.CharField(
        max_length=10,
        choices=[
            ("pending", "Pending"),
            ("approved", "Approved"),
            ("denied", "Denied"),
        ],
        default="pending",
    )
    requested_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-requested_at"]
