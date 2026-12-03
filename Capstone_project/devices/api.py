import json

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods

from .models import Alert, Device, EditAccessRequest


def can_edit(user):
    return user.is_superuser or user.has_perm('devices.change_device')


def serialize_device(device):
    return {
        'device_id': device.device_id, 'name': device.device_name,
        'device_type': device.device_type.lower(), 'ip_address': device.ip_address,
        'status': device.status.lower(), 'location': device.location,
    }


def read_payload(request):
    try:
        payload = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


@ensure_csrf_cookie
@require_http_methods(['GET', 'POST'])
def devices(request):
    if not request.user.is_authenticated:
        return JsonResponse({'detail': 'Authentication required.'}, status=401)
    if request.method == 'POST':
        if not can_edit(request.user):
            return JsonResponse({'detail': 'Editing access required.'}, status=403)
        payload = read_payload(request)
        fields = ('device_id', 'name', 'device_type', 'ip_address', 'location')
        if payload is None or any(not isinstance(payload.get(field), str) for field in fields):
            return JsonResponse({'detail': 'Invalid device details.'}, status=422)
        device = Device(
            device_id=payload['device_id'].strip(), device_name=payload['name'].strip(),
            device_type=payload['device_type'].strip().title(), ip_address=payload['ip_address'].strip(),
            location=payload['location'].strip(),
        )
        if Device.objects.filter(device_id__iexact=device.device_id).exists():
            return JsonResponse({'detail': 'Device ID already exists.'}, status=409)
        try:
            device.full_clean()
            device.save()
        except ValidationError as error:
            if 'ip_address' in error.message_dict and Device.objects.filter(ip_address=device.ip_address).exists():
                return JsonResponse({'detail': 'IP address is already assigned to another device.'}, status=409)
            if 'device_id' in error.message_dict and Device.objects.filter(device_id=device.device_id).exists():
                return JsonResponse({'detail': 'Device ID already exists.'}, status=409)
            if 'device_id' in error.message_dict:
                return JsonResponse({'detail': error.message_dict['device_id'][0]}, status=409 if 'already' in error.message_dict['device_id'][0] else 422)
            if 'device_name' in error.message_dict:
                return JsonResponse({'detail': error.message_dict['device_name'][0]}, status=409 if 'already' in error.message_dict['device_name'][0] else 422)
            if 'location' in error.message_dict:
                return JsonResponse({'detail': error.message_dict['location'][0]}, status=422)
            return JsonResponse({'detail': 'Invalid device details.'}, status=422)
        except IntegrityError:
            return JsonResponse({'detail': 'Device ID or IP address already exists.'}, status=409)
        return JsonResponse(serialize_device(device), status=201)
    inventory = Device.objects.all()
    search = request.GET.get('search', '').strip()
    if search:
        inventory = inventory.filter(
            Q(device_name__icontains=search) | Q(device_id__icontains=search)
            | Q(ip_address__icontains=search) | Q(location__icontains=search)
            | Q(device_type__icontains=search)
        )
    for parameter in ('status', 'device_type'):
        if request.GET.get(parameter):
            inventory = inventory.filter(**{f'{parameter}__iexact': request.GET[parameter]})
    return JsonResponse([serialize_device(device) for device in inventory], safe=False)


@require_http_methods(['PATCH'])
def status(request, device_id):
    if not request.user.is_authenticated:
        return JsonResponse({'detail': 'Authentication required.'}, status=401)
    if not can_edit(request.user):
        return JsonResponse({'detail': 'Editing access required.'}, status=403)
    payload = read_payload(request)
    if payload is None or payload.get('status') not in ('online', 'offline'):
        return JsonResponse({'detail': 'Invalid status.'}, status=422)
    with transaction.atomic():
        device = Device.objects.select_for_update().filter(device_id=device_id).first()
        if device is None:
            return JsonResponse({'detail': 'Device not found.'}, status=404)
        device.status = payload['status'].title()
        device.save(update_fields=['status'])
    return JsonResponse(serialize_device(device))


@require_http_methods(['PUT'])
def edit_device(request, device_id):
    if not request.user.is_authenticated:
        return JsonResponse({'detail': 'Authentication required.'}, status=401)
    if not can_edit(request.user):
        return JsonResponse({'detail': 'Editing access required.'}, status=403)
    payload = read_payload(request)
    fields = ('name', 'device_type', 'ip_address', 'location')
    if payload is None or any(not isinstance(payload.get(field), str) for field in fields):
        return JsonResponse({'detail': 'Invalid device details.'}, status=422)
    with transaction.atomic():
        device = Device.objects.select_for_update().filter(device_id=device_id).first()
        if device is None:
            return JsonResponse({'detail': 'Device not found.'}, status=404)
        if 'device_id' in payload:
            if not isinstance(payload['device_id'], str):
                return JsonResponse({'detail': 'Invalid device ID.'}, status=422)
            device.device_id = payload['device_id'].strip()
        device.device_name = payload['name'].strip()
        device.device_type = payload['device_type'].strip().title()
        device.ip_address = payload['ip_address'].strip()
        device.location = payload['location'].strip()
        try:
            device.full_clean(exclude=['device_id'] if device.device_id == device_id else None)
            device.save(update_fields=['device_id', 'device_name', 'device_type', 'ip_address', 'location'])
        except ValidationError as error:
            if 'ip_address' in error.message_dict and Device.objects.filter(ip_address=device.ip_address).exclude(pk=device.pk).exists():
                return JsonResponse({'detail': 'IP address is already assigned to another device.'}, status=409)
            if 'device_name' in error.message_dict:
                return JsonResponse({'detail': error.message_dict['device_name'][0]}, status=409 if 'already' in error.message_dict['device_name'][0] else 422)
            if 'location' in error.message_dict:
                return JsonResponse({'detail': error.message_dict['location'][0]}, status=422)
            if 'device_id' in error.message_dict:
                return JsonResponse({'detail': error.message_dict['device_id'][0]}, status=409 if 'already' in error.message_dict['device_id'][0] else 422)
            return JsonResponse({'detail': 'Invalid device details.'}, status=422)
        except IntegrityError:
            return JsonResponse({'detail': 'Device ID or IP address already exists.'}, status=409)
    return JsonResponse(serialize_device(device))


@require_http_methods(['GET', 'POST'])
def access(request):
    if not request.user.is_authenticated:
        return JsonResponse({'detail': 'Authentication required.'}, status=401)
    if request.method == 'POST' and not can_edit(request.user):
        access_request, created = EditAccessRequest.objects.get_or_create(user=request.user)
        if not created and access_request.status != 'pending':
            access_request.status = 'pending'
            access_request.save(update_fields=['status'])
    access_request = EditAccessRequest.objects.filter(user=request.user).first()
    return JsonResponse({'can_edit': can_edit(request.user), 'is_admin': request.user.is_superuser,
                         'request_status': access_request.status if access_request else None})


@require_GET
def alerts(request):
    if not request.user.is_authenticated:
        return JsonResponse({'detail': 'Authentication required.'}, status=401)
    return JsonResponse(list(Alert.objects.values('device_id', 'message', 'timestamp')[:100]), safe=False)


@require_GET
def probe(request, device_id):
    if not request.user.is_authenticated:
        return JsonResponse({'detail': 'Authentication required.'}, status=401)
    if not Device.objects.filter(device_id=device_id).exists():
        return JsonResponse({'detail': 'Device not found.'}, status=404)
    return JsonResponse({'device_id': device_id, 'reachable': True, 'simulated': True})