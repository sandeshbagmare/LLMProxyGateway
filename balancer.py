"""
Load balancer — round-robin and fallback strategies for virtual models.
Thread-safe in-memory counter per virtual model.
"""

import threading
from database import fetch_all


class LoadBalancer:
    """Manages provider selection for virtual models."""

    def __init__(self):
        self._counters: dict[str, int] = {}
        self._lock = threading.Lock()

    def _next_index(self, model_id: str, provider_count: int) -> int:
        """Get the next round-robin index for a virtual model."""
        with self._lock:
            current = self._counters.get(model_id, -1)
            next_idx = (current + 1) % provider_count
            self._counters[model_id] = next_idx
            return next_idx

    async def get_providers_ordered(self, virtual_model_id: str, strategy: str) -> list[dict]:
        """
        Return providers in the order they should be tried.

        - single: returns the first provider
        - round_robin: rotates through providers
        - fallback: returns all providers in priority order (caller tries each)
        """
        links = await fetch_all(
            """
            SELECT mpl.provider_model_name, mpl.priority,
                   p.id as provider_id, p.name as provider_name,
                   p.type as provider_type, p.base_url, p.api_key
            FROM model_provider_links mpl
            JOIN providers p ON p.id = mpl.provider_id
            WHERE mpl.virtual_model_id = ?
            ORDER BY mpl.priority ASC
            """,
            (virtual_model_id,),
        )

        if not links:
            return []

        if strategy == "round_robin":
            idx = self._next_index(virtual_model_id, len(links))
            # Reorder: start from idx, wrap around
            ordered = links[idx:] + links[:idx]
            return ordered

        if strategy == "fallback":
            # Already sorted by priority
            return links

        # single — just the first one
        return [links[0]]

    def reset(self, model_id: str | None = None):
        """Reset counters. If model_id given, reset just that one."""
        with self._lock:
            if model_id:
                self._counters.pop(model_id, None)
            else:
                self._counters.clear()


# Global singleton
balancer = LoadBalancer()
