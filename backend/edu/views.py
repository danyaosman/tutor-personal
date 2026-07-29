from django.conf import settings
from django.db import connection
from redis import Redis
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from edu.task_queue import RESOURCE_WORKER_HEARTBEAT_KEY


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        checks = {
            "database": self.database_is_ready(),
            "redis": False,
            "resource_worker": False,
        }
        try:
            redis_client = Redis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=1,
                socket_timeout=1,
            )
            checks["redis"] = bool(redis_client.ping())
            checks["resource_worker"] = bool(
                redis_client.exists(RESOURCE_WORKER_HEARTBEAT_KEY)
            )
        except Exception:
            pass

        healthy = all(checks.values())
        return Response(
            {
                "status": "ok" if healthy else "degraded",
                "checks": {
                    name: "ok" if ready else "unavailable"
                    for name, ready in checks.items()
                },
            },
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    @staticmethod
    def database_is_ready():
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            return True
        except Exception:
            return False
