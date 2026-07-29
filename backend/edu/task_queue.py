import dramatiq
import logging
import threading
import time
from django.conf import settings
from dramatiq.brokers.redis import RedisBroker
from dramatiq.brokers.stub import StubBroker
from dramatiq.middleware import Middleware


RESOURCE_WORKER_HEARTBEAT_KEY = "edumind:resource-worker:heartbeat"
RESOURCE_WORKER_HEARTBEAT_TTL_SECONDS = 30
logger = logging.getLogger(__name__)


class ResourceWorkerHeartbeat(Middleware):
    """Publish a short-lived heartbeat while the resource worker is alive."""

    def __init__(self):
        self.stop_event = threading.Event()
        self.thread = None

    def after_worker_boot(self, broker, worker):
        self.stop_event.clear()

        def publish_heartbeat():
            while not self.stop_event.is_set():
                try:
                    broker.client.set(
                        RESOURCE_WORKER_HEARTBEAT_KEY,
                        str(time.time()),
                        ex=RESOURCE_WORKER_HEARTBEAT_TTL_SECONDS,
                    )
                except Exception:
                    logger.exception("Could not publish the resource worker heartbeat.")
                self.stop_event.wait(10)

        self.thread = threading.Thread(
            target=publish_heartbeat,
            name="resource-worker-heartbeat",
            daemon=True,
        )
        self.thread.start()

    def before_worker_shutdown(self, broker, worker):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=2)
        try:
            broker.client.delete(RESOURCE_WORKER_HEARTBEAT_KEY)
        except Exception:
            logger.exception("Could not clear the resource worker heartbeat.")


if settings.TESTING:
    broker = StubBroker()
else:
    broker = RedisBroker(url=settings.REDIS_URL, namespace="edumind")
    broker.add_middleware(ResourceWorkerHeartbeat())

dramatiq.set_broker(broker)
