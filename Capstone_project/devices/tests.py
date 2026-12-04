import json
import sqlite3
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Alert, Device


class DeviceTests(TestCase):
    def setUp(self):
        Device.objects.create(
            device_id="RTR-TEST",
            device_name="Test Router",
            device_type="Router",
            ip_address="192.168.1.1",
            status="Online",
            location="Chennai",
        )

    def test_device_defaults_and_string(self):
        device = Device.objects.create(
            device_id="SRV-TEST",
            device_name="Test Server",
            device_type="Server",
            ip_address="10.0.0.1",
            location="Bengaluru",
        )
        self.assertEqual(device.status, "Online")
        self.assertIn("SRV-TEST", str(device))

    def test_api_inventory_requires_login_and_uses_shared_devices(self):
        url = reverse("devices:api_devices")
        self.assertEqual(self.client.get(url).status_code, 401)
        user = get_user_model().objects.create_user(
            username="operator", password="test-password"
        )
        self.client.force_login(user)
        response = self.client.get(url, {"status": "online", "search": "chennai"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["device_id"], "RTR-TEST")
        self.assertEqual(response.json()[0]["device_type"], "router")
        self.assertEqual(response.json()[0]["location"], "Chennai")

    def test_device_id_is_unique(self):
        with self.assertRaises(Exception):
            Device.objects.create(
                device_id="RTR-TEST",
                device_name="Duplicate",
                device_type="Router",
                ip_address="192.168.1.2",
                location="Mumbai",
            )

    def test_dashboard_counts(self):
        user = get_user_model().objects.create_user(
            username="reader", password="test-password"
        )
        self.client.force_login(user)
        Device.objects.create(
            device_id="SW-TEST",
            device_name="Test Switch",
            device_type="Switch",
            ip_address="10.0.0.2",
            status="Offline",
            location="Bengaluru",
        )
        response = self.client.get(reverse("devices:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_devices"], 2)
        self.assertEqual(response.context["online_devices"], 1)
        self.assertEqual(response.context["offline_devices"], 1)
        self.assertEqual(response.context["location_count"], 2)

    def test_inventory_search_and_filters(self):
        user = get_user_model().objects.create_user(
            username="reader", password="test-password"
        )
        self.client.force_login(user)
        response = self.client.get(
            reverse("devices:device_list"),
            {
                "search": "Test",
                "device_type": "Router",
                "status": "Online",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "RTR-TEST")

    def test_empty_inventory_state(self):
        user = get_user_model().objects.create_user(
            username="reader", password="test-password"
        )
        self.client.force_login(user)
        response = self.client.get(
            reverse("devices:device_list"), {"search": "NoSuchDevice"}
        )
        self.assertContains(response, "No devices match")


class SeedTests(TestCase):
    def test_seed_is_idempotent_and_preserves_existing_records(self):
        Device.objects.create(
            device_id="LEARNER-1",
            device_name="Learner Device",
            device_type="Server",
            ip_address="172.20.0.10",
            location="Chennai",
        )

        call_command("seed_devices", stdout=StringIO())
        call_command("seed_devices", stdout=StringIO())

        self.assertEqual(Device.objects.count(), 16)
        self.assertTrue(Device.objects.filter(device_id="LEARNER-1").exists())
        self.assertEqual(Device.objects.filter(status="Online").count(), 12)
        self.assertEqual(Device.objects.filter(status="Offline").count(), 4)


class SignupTests(TestCase):
    @override_settings(DEBUG=True)
    def test_first_local_account_is_admin_and_later_accounts_are_read_only(self):
        signup = reverse("signup")
        response = self.client.post(
            signup,
            {
                "username": "owner",
                "password1": "Strong-pass-4928!",
                "password2": "Strong-pass-4928!",
            },
        )
        self.assertRedirects(response, "/")
        owner = get_user_model().objects.get(username="owner")
        self.assertTrue(owner.is_staff and owner.is_superuser)
        self.client.post(reverse("logout"))
        self.client.post(
            signup,
            {
                "username": "reader",
                "password1": "Strong-pass-4928!",
                "password2": "Strong-pass-4928!",
                "is_superuser": "true",
            },
        )
        reader = get_user_model().objects.get(username="reader")
        self.assertFalse(reader.is_staff or reader.is_superuser)

    def test_invalid_password_does_not_create_account(self):
        response = self.client.post(
            reverse("signup"),
            {"username": "owner", "password1": "123", "password2": "123"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(get_user_model().objects.exists())

    @override_settings(DEBUG=False)
    def test_production_signup_does_not_create_admin(self):
        self.client.post(
            reverse("signup"),
            {
                "username": "reader",
                "password1": "Strong-pass-4928!",
                "password2": "Strong-pass-4928!",
            },
        )
        user = get_user_model().objects.get(username="reader")
        self.assertFalse(user.is_staff or user.is_superuser)

    @override_settings(DEBUG=True)
    def test_remote_signup_does_not_create_admin(self):
        self.client.post(
            reverse("signup"),
            {
                "username": "reader",
                "password1": "Strong-pass-4928!",
                "password2": "Strong-pass-4928!",
            },
            REMOTE_ADDR="192.0.2.1",
        )
        user = get_user_model().objects.get(username="reader")
        self.assertFalse(user.is_staff or user.is_superuser)

    def test_signup_requires_csrf(self):
        from django.test import Client

        client = Client(enforce_csrf_checks=True)
        response = client.post(
            reverse("signup"),
            {
                "username": "owner",
                "password1": "Strong-pass-4928!",
                "password2": "Strong-pass-4928!",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(get_user_model().objects.exists())


class DeviceIdFormatTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="admin", password="test-password"
        )
        self.client.force_login(self.admin)

    def test_device_ids_use_location_type_and_number_names_are_unmodified(self):
        url = reverse("devices:api_devices")
        payload = {
            "device_id": "chn-rtr-101",
            "name": "Chennai Core Router",
            "device_type": "router",
            "ip_address": "192.168.10.1",
            "location": "Chennai",
        }
        response = self.client.post(
            url, json.dumps(payload), content_type="application/json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["device_id"], "CHN-RTR-101")
        self.assertEqual(response.json()["name"], "Chennai Core Router")
        payload.update(device_id="CHN-RTR-102", ip_address="192.168.10.2")
        self.assertEqual(
            self.client.post(
                url, json.dumps(payload), content_type="application/json"
            ).status_code,
            201,
        )
        payload.update(device_id="CHN-SW-103", ip_address="192.168.10.3")
        self.assertEqual(
            self.client.post(
                url, json.dumps(payload), content_type="application/json"
            ).status_code,
            422,
        )
        payload.update(device_id="CHN-RTR-101", ip_address="192.168.10.4")
        self.assertEqual(
            self.client.post(
                url, json.dumps(payload), content_type="application/json"
            ).status_code,
            409,
        )

    def test_edit_moves_id_and_preserves_alert_reference(self):
        device = Device.objects.create(
            device_id="CHN-RTR-101",
            device_name="Core Router",
            device_type="Router",
            ip_address="192.168.10.1",
            location="Chennai",
        )
        Alert.objects.create(device_id=device.device_id, message="Historical alert")
        payload = {
            "device_id": "BGL-SW-101",
            "name": "Core Router",
            "device_type": "switch",
            "ip_address": "192.168.10.1",
            "location": "Bangalore",
        }
        response = self.client.put(
            reverse("devices:api_edit_device", args=["CHN-RTR-101"]),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["device_id"], "BGL-SW-101")
        self.assertEqual(Alert.objects.get().device_id, "BGL-SW-101")

    def test_edit_rejects_mismatched_id_and_preserves_legacy_id(self):
        Device.objects.create(
            device_id="CHN-RTR-101",
            device_name="Core Router",
            device_type="Router",
            ip_address="192.168.10.1",
            location="Chennai",
        )
        payload = {
            "name": "Core Router",
            "device_type": "switch",
            "ip_address": "192.168.10.1",
            "location": "Chennai",
        }
        response = self.client.put(
            reverse("devices:api_edit_device", args=["CHN-RTR-101"]),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 422)
        Device.objects.create(
            device_id="RTR-1",
            device_name="Old Router",
            device_type="Router",
            ip_address="192.168.10.2",
            location="Chennai",
        )
        payload.update(name="Old Router", ip_address="192.168.10.2")
        response = self.client.put(
            reverse("devices:api_edit_device", args=["RTR-1"]),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["device_id"], "RTR-1")

    def test_existing_lowercase_structured_id_is_not_silently_renamed(self):
        Device.objects.create(
            device_id="chn-rtr-301",
            device_name="Router",
            device_type="Router",
            ip_address="192.168.10.3",
            location="Chennai",
        )
        payload = {
            "name": "Updated router",
            "device_type": "router",
            "ip_address": "192.168.10.3",
            "location": "Chennai",
        }
        response = self.client.put(
            reverse("devices:api_edit_device", args=["chn-rtr-301"]),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["device_id"], "chn-rtr-301")
        payload["device_type"] = "switch"
        response = self.client.put(
            reverse("devices:api_edit_device", args=["chn-rtr-301"]),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 422)


class UnifiedApiTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_superuser(
            username="staff", password="test-password"
        )
        self.reader = get_user_model().objects.create_user(
            username="reader", password="test-password"
        )
        self.device = Device.objects.create(
            device_id="RTR-1",
            device_name="Router",
            device_type="Router",
            ip_address="192.168.1.1",
            location="Office",
        )

    def test_staff_status_transition_creates_one_alert(self):
        self.client.force_login(self.staff)
        url = reverse("devices:api_status", args=["RTR-1"])
        for _ in range(2):
            response = self.client.patch(
                url, json.dumps({"status": "offline"}), content_type="application/json"
            )
            self.assertEqual(response.status_code, 200)
        self.assertEqual(Alert.objects.count(), 1)
        self.assertEqual(
            self.client.get(reverse("devices:api_alerts")).json()[0]["device_id"],
            "RTR-1",
        )
        self.assertTrue(
            self.client.get(reverse("devices:api_probe", args=["RTR-1"])).json()[
                "simulated"
            ]
        )

    def test_readers_cannot_change_inventory(self):
        self.client.force_login(self.reader)
        response = self.client.patch(
            reverse("devices:api_status", args=["RTR-1"]),
            json.dumps({"status": "offline"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, "Online")

    def test_writes_require_csrf(self):
        from django.test import Client

        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        url = reverse("devices:api_devices")
        payload = {
            "device_id": "OFF-SW-1",
            "name": "Switch",
            "device_type": "switch",
            "ip_address": "192.168.1.2",
            "location": "Office",
        }
        self.assertEqual(
            client.post(
                url, json.dumps(payload), content_type="application/json"
            ).status_code,
            403,
        )
        client.get(url)
        response = client.post(
            url,
            json.dumps(payload),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Device.objects.get(device_id="OFF-SW-1").location, "Office")

    def test_api_rejects_duplicate_ip_and_invalid_id(self):
        self.client.force_login(self.staff)
        payload = {
            "device_id": "OFF-SW-1",
            "name": "Switch",
            "device_type": "switch",
            "ip_address": "192.168.1.1",
            "location": "Office",
        }
        response = self.client.post(
            reverse("devices:api_devices"),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn("IP address", response.json()["detail"])
        payload.update(device_id="bad/id", ip_address="192.168.1.2")
        response = self.client.post(
            reverse("devices:api_devices"),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 422)
        payload.update(device_id="rtr-1", ip_address="192.168.1.2")
        response = self.client.post(
            reverse("devices:api_devices"),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)

    def test_api_rejects_malformed_ip_on_create_and_edit(self):
        self.client.force_login(self.staff)
        create_payload = {
            "device_id": "OFF-SW-1",
            "name": "Switch",
            "device_type": "switch",
            "ip_address": "not-an-ip",
            "location": "Office",
        }
        response = self.client.post(
            reverse("devices:api_devices"),
            json.dumps(create_payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("IPv4", response.json()["detail"])

        edit_payload = {
            "name": "Router",
            "device_type": "router",
            "ip_address": "not-an-ip",
            "location": "Office",
        }
        response = self.client.put(
            reverse("devices:api_edit_device", args=["RTR-1"]),
            json.dumps(edit_payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("IPv4", response.json()["detail"])
        self.device.refresh_from_db()
        self.assertEqual(self.device.ip_address, "192.168.1.1")

    def test_device_id_requires_prefix_and_digits_and_normalizes_case(self):
        self.client.force_login(self.staff)
        url = reverse("devices:api_devices")
        payload = {
            "device_id": "off-sw-123",
            "name": "Switch",
            "device_type": "switch",
            "ip_address": "192.168.1.2",
            "location": "Office",
        }
        for invalid in (
            "ROUTER",
            "123",
            "RTR-ABC",
            "R-123",
            "RTR--123",
            "RTR 123",
            "RTR-1234567890123",
        ):
            payload["device_id"] = invalid
            response = self.client.post(
                url, json.dumps(payload), content_type="application/json"
            )
            self.assertEqual(response.status_code, 422, invalid)
        payload["device_id"] = "off-sw-123"
        response = self.client.post(
            url, json.dumps(payload), content_type="application/json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["device_id"], "OFF-SW-123")

    def test_device_id_validation_applies_to_admin_changes_and_keeps_legacy_ids(self):
        from django.core.exceptions import ValidationError

        legacy = Device.objects.create(
            device_id="OLD-TEST",
            device_name="Legacy",
            device_type="Switch",
            ip_address="192.168.1.3",
            location="Office",
        )
        legacy.full_clean()
        self.assertEqual(legacy.device_id, "OLD-TEST")
        legacy.device_id = "bad-id"
        with self.assertRaises(ValidationError):
            legacy.full_clean()
        legacy.device_id = "rtr-1"
        with self.assertRaises(ValidationError):
            legacy.full_clean()
        legacy.device_id = "off-sw-301"
        legacy.full_clean()
        self.assertEqual(legacy.device_id, "OFF-SW-301")

    def test_access_request_requires_csrf(self):
        from django.test import Client

        client = Client(enforce_csrf_checks=True)
        client.force_login(self.reader)
        self.assertEqual(client.post(reverse("devices:api_access")).status_code, 403)

    def test_edit_access_approval_and_revocation(self):
        self.client.force_login(self.reader)
        access_url = reverse("devices:api_access")
        edit_url = reverse("devices:api_edit_device", args=["RTR-1"])
        details = {
            "name": "Updated router",
            "device_type": "router",
            "ip_address": "192.168.1.3",
            "location": "Office",
        }
        self.assertEqual(
            self.client.put(
                edit_url, json.dumps(details), content_type="application/json"
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(access_url).json()["request_status"], "pending"
        )
        self.client.force_login(self.staff)
        from .models import EditAccessRequest

        access_request = EditAccessRequest.objects.get(user=self.reader)
        response = self.client.post(
            "/admin/devices/editaccessrequest/",
            {
                "action": "approve_requests",
                "_selected_action": [str(access_request.pk)],
            },
        )
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.reader)
        self.assertTrue(self.client.get(access_url).json()["can_edit"])
        self.assertEqual(
            self.client.put(
                edit_url, json.dumps(details), content_type="application/json"
            ).status_code,
            200,
        )
        self.assertFalse(get_user_model().objects.get(pk=self.reader.pk).is_staff)
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.client.force_login(self.staff)
        self.client.post(
            "/admin/devices/editaccessrequest/",
            {
                "action": "deny_requests",
                "_selected_action": [str(access_request.pk)],
            },
        )
        self.client.force_login(self.reader)
        self.assertFalse(self.client.get(access_url).json()["can_edit"])
        self.assertEqual(
            self.client.put(
                edit_url, json.dumps(details), content_type="application/json"
            ).status_code,
            403,
        )

    def test_edit_rejects_duplicate_ip_and_keeps_original(self):
        Device.objects.create(
            device_id="SW-1",
            device_name="Switch",
            device_type="Switch",
            ip_address="192.168.1.2",
            location="Office",
        )
        self.client.force_login(self.staff)
        response = self.client.put(
            reverse("devices:api_edit_device", args=["RTR-1"]),
            json.dumps(
                {
                    "name": "Router",
                    "device_type": "router",
                    "ip_address": "192.168.1.2",
                    "location": "Office",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)
        self.device.refresh_from_db()
        self.assertEqual(self.device.ip_address, "192.168.1.1")

    def test_non_superuser_staff_cannot_access_admin(self):
        staff = get_user_model().objects.create_user(
            username="otherstaff", password="test-password", is_staff=True
        )
        self.client.force_login(staff)
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_ip_uniqueness_is_enforced_by_database(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError), transaction.atomic():
            Device.objects.create(
                device_id="SW-1",
                device_name="Switch",
                device_type="Switch",
                ip_address="192.168.1.1",
                location="Office",
            )

    def test_admin_model_save_also_records_transition(self):
        self.device.status = "Offline"
        self.device.save()
        self.assertEqual(Alert.objects.count(), 1)

    def test_login_and_logout_for_read_only_user(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        response = self.client.post(
            reverse("login"), {"username": "reader", "password": "test-password"}
        )
        self.assertRedirects(response, "/")
        self.assertEqual(
            self.client.get(reverse("devices:api_devices")).status_code, 200
        )
        self.assertEqual(self.client.post(reverse("logout")).status_code, 302)
        self.assertEqual(
            self.client.get(reverse("devices:api_devices")).status_code, 401
        )

    def test_import_is_repeatable_and_preserves_existing_devices(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.db"
            with sqlite3.connect(source) as connection:
                connection.execute(
                    "CREATE TABLE devices (device_id TEXT, name TEXT, device_type TEXT, ip_address TEXT, status TEXT)"
                )
                connection.execute(
                    "CREATE TABLE alerts (device_id TEXT, message TEXT, timestamp TEXT)"
                )
                connection.execute(
                    "INSERT INTO devices VALUES (?, ?, ?, ?, ?)",
                    ("RTR-1", "Do not overwrite", "router", "10.0.0.1", "offline"),
                )
                connection.execute(
                    "INSERT INTO devices VALUES (?, ?, ?, ?, ?)",
                    ("SW-1", "Imported switch", "switch", "10.0.0.2", "offline"),
                )
                connection.execute(
                    "INSERT INTO alerts VALUES (?, ?, ?)",
                    ("SW-1", "Device SW-1 went offline.", "2026-01-01 12:00:00"),
                )
            for _ in range(2):
                call_command("import_netpulse", str(source), stdout=StringIO())
        self.assertEqual(Device.objects.count(), 2)
        self.assertEqual(Device.objects.get(device_id="RTR-1").device_name, "Router")
        self.assertEqual(Device.objects.get(device_id="SW-1").location, "Unspecified")
        self.assertEqual(Alert.objects.count(), 1)
