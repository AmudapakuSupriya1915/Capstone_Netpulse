from django.urls import path

from . import api, views

app_name = "devices"

urlpatterns = [
    path("api/devices", api.devices, name="api_devices"),
    path("api/devices/<str:device_id>", api.edit_device, name="api_edit_device"),
    path("api/devices/<str:device_id>/status", api.status, name="api_status"),
    path("api/devices/<str:device_id>/probe", api.probe, name="api_probe"),
    path("api/alerts", api.alerts, name="api_alerts"),
    path("api/access", api.access, name="api_access"),
    path("", views.frontend, name="frontend"),
    path("overview/", views.dashboard, name="dashboard"),
    path("devices/", views.device_list, name="device_list"),
]
