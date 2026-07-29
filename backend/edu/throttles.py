from rest_framework.permissions import SAFE_METHODS
from rest_framework.throttling import ScopedRateThrottle


class MutationScopedRateThrottle(ScopedRateThrottle):
    """Throttle expensive writes while leaving read-only page refreshes unaffected."""

    def allow_request(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return super().allow_request(request, view)
