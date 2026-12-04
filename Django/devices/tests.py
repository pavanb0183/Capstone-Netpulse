from django.contrib import admin
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .models import Device


class DeviceModelTests(TestCase):
    def make_device(self, device_id="RTR-001"):
        return Device.objects.create(
            device_id=device_id,
            device_name="Core Router",
            device_type=Device.DeviceType.ROUTER,
            ip_address="192.168.1.1",
            location="Chennai",
        )

    def test_default_status_is_online(self):
        device = self.make_device()
        self.assertEqual(device.status, Device.Status.ONLINE)

    def test_device_id_is_unique(self):
        self.make_device()
        with self.assertRaises(IntegrityError):
            self.make_device()

    def test_str_is_readable(self):
        device = self.make_device()
        self.assertEqual(str(device), "RTR-001 - Core Router")

    def test_device_is_registered_in_admin(self):
        self.assertIn(Device, admin.site._registry)


class DeviceDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Device.objects.create(device_id="RTR-101", device_name="Branch Router", device_type="Router", ip_address="192.168.60.11", status="Online", location="Chennai")
        Device.objects.create(device_id="SW-102", device_name="Floor Switch", device_type="Switch", ip_address="10.20.60.21", status="Offline", location="Bengaluru")

    def test_dashboard_counts_are_from_database(self):
        response = self.client.get(reverse("devices:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_devices"], 2)
        self.assertEqual(response.context["online_count"], 1)
        self.assertEqual(response.context["offline_count"], 1)
        self.assertEqual(response.context["location_count"], 2)

    def test_inventory_search(self):
        response = self.client.get(reverse("devices:device_list"), {"search": "Branch"})
        self.assertContains(response, "RTR-101")
        self.assertNotContains(response, "SW-102")

    def test_inventory_status_and_type_filters(self):
        response = self.client.get(reverse("devices:device_list"), {"status": "Offline", "device_type": "Switch"})
        self.assertContains(response, "SW-102")
        self.assertNotContains(response, "RTR-101")

    def test_empty_inventory_state(self):
        Device.objects.all().delete()
        response = self.client.get(reverse("devices:device_list"))
        self.assertContains(response, "No devices")


class SeedDeviceTests(TestCase):
    def test_seed_is_idempotent_and_preserves_existing_record(self):
        from django.core.management import call_command

        Device.objects.create(
            device_id="CUSTOM-1",
            device_name="Existing Learner Device",
            device_type="Router",
            ip_address="10.10.10.10",
            status="Offline",
            location="Mumbai",
        )

        call_command("seed_devices")
        call_command("seed_devices")

        self.assertEqual(Device.objects.count(), 16)
        self.assertTrue(Device.objects.filter(device_id="CUSTOM-1").exists())
        self.assertEqual(Device.objects.filter(status="Online").count(), 11)
        self.assertEqual(Device.objects.filter(status="Offline").count(), 5)

    def test_seed_dashboard_filter_counts_on_fresh_database(self):
        from django.core.management import call_command

        call_command("seed_devices")

        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(Device.objects.filter(status="Online").count(), 11)
        self.assertEqual(Device.objects.filter(status="Offline").count(), 4)
        self.assertEqual(Device.objects.filter(device_type="Router").count(), 5)
        self.assertEqual(Device.objects.filter(location="Chennai").count(), 3)

        response = self.client.get(reverse("devices:dashboard"))
        self.assertEqual(response.context["total_devices"], 15)
        self.assertEqual(response.context["online_count"], 11)
        self.assertEqual(response.context["offline_count"], 4)
        self.assertEqual(response.context["location_count"], 5)
