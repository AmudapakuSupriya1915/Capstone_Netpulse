from django.contrib import admin
from django.contrib.auth.models import Permission

from .models import Device, EditAccessRequest


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = (
        "device_id",
        "device_name",
        "device_type",
        "ip_address",
        "status",
        "location",
    )
    search_fields = ("device_id", "device_name", "ip_address")
    list_filter = ("device_type", "status")
    ordering = ("device_id",)


@admin.register(EditAccessRequest)
class EditAccessRequestAdmin(admin.ModelAdmin):
    list_display = ("user", "status", "requested_at")
    list_filter = ("status",)
    readonly_fields = ("user", "status", "requested_at")
    actions = ("approve_requests", "deny_requests")

    @admin.action(description="Approve device editing access")
    def approve_requests(self, request, queryset):
        permission = Permission.objects.get(
            content_type__app_label="devices", codename="change_device"
        )
        for access_request in queryset.select_related("user"):
            access_request.user.user_permissions.add(permission)
            access_request.status = "approved"
            access_request.save(update_fields=["status"])

    @admin.action(description="Deny or revoke device editing access")
    def deny_requests(self, request, queryset):
        permission = Permission.objects.get(
            content_type__app_label="devices", codename="change_device"
        )
        for access_request in queryset.select_related("user"):
            access_request.user.user_permissions.remove(permission)
            access_request.status = "denied"
            access_request.save(update_fields=["status"])
