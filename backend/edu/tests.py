from unittest.mock import Mock, patch

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase


class HealthViewTests(APITestCase):
    @patch("edu.views.Redis.from_url")
    @patch("edu.views.HealthView.database_is_ready", return_value=True)
    def test_health_reports_all_required_services(self, database_is_ready, from_url):
        redis_client = Mock()
        redis_client.ping.return_value = True
        redis_client.exists.return_value = 1
        from_url.return_value = redis_client

        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "ok")
        self.assertEqual(
            response.data["checks"],
            {"database": "ok", "redis": "ok", "resource_worker": "ok"},
        )

    @patch("edu.views.Redis.from_url")
    @patch("edu.views.HealthView.database_is_ready", return_value=True)
    def test_health_is_degraded_when_worker_is_offline(self, database_is_ready, from_url):
        redis_client = Mock()
        redis_client.ping.return_value = True
        redis_client.exists.return_value = 0
        from_url.return_value = redis_client

        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(response.data["checks"]["resource_worker"], "unavailable")
