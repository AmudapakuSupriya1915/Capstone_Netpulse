from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .models import AdminBootstrap, Device


@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("devices:frontend")
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    bootstrap_available = (
        settings.DEBUG
        and request.META.get("REMOTE_ADDR") in ("127.0.0.1", "::1")
        and not get_user_model().objects.exists()
        and not AdminBootstrap.objects.exists()
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            make_admin = False
            if bootstrap_available:
                try:
                    with transaction.atomic():
                        AdminBootstrap.objects.create(pk=1)
                    make_admin = not get_user_model().objects.exists()
                except IntegrityError:
                    pass
            user = form.save(commit=False)
            user.is_staff = make_admin
            user.is_superuser = make_admin
            user.save()
        login(request, user)
        return redirect("devices:frontend")
    return render(
        request,
        "devices/signup.html",
        {"form": form, "bootstrap_available": bootstrap_available},
    )


@login_required
def frontend(request):
    index = settings.NETPULSE_FRONTEND_DIST / "index.html"
    if not index.is_file():
        return dashboard(request)
    return FileResponse(index.open("rb"), content_type="text/html")


@login_required
def dashboard(request):
    devices = Device.objects.all()
    context = {
        "total_devices": devices.count(),
        "online_devices": devices.filter(status=Device.Status.ONLINE).count(),
        "offline_devices": devices.filter(status=Device.Status.OFFLINE).count(),
        "location_count": devices.values("location").distinct().count(),
    }
    return render(request, "devices/dashboard.html", context)


@login_required
def device_list(request):
    devices = Device.objects.all()
    search = request.GET.get("search", "").strip()
    device_type = request.GET.get("device_type", "").strip()
    status = request.GET.get("status", "").strip()

    if search:
        devices = devices.filter(
            Q(device_name__icontains=search)
            | Q(device_id__icontains=search)
            | Q(ip_address__icontains=search)
            | Q(location__icontains=search)
        )
    if device_type:
        devices = devices.filter(device_type=device_type)
    if status:
        devices = devices.filter(status=status)

    context = {
        "devices": devices,
        "search": search,
        "device_type": device_type,
        "status": status,
        "device_types": Device.DeviceType.values,
        "statuses": Device.Status.values,
    }
    return render(request, "devices/device_list.html", context)
