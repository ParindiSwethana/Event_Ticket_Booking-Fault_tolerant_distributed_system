import threading
import time
from typing import Set


class FaultInjector:
    """Simulates node crashes, artificial network delays, and network partitions."""

    def __init__(self, node_id: str) -> None:
        self.node_id = node_id
        self.crashed: bool = False
        self.delay_ms: int = 0
        self.isolated_peers: Set[str] = set()
        self._lock = threading.Lock()

    def set_crashed(self, crashed: bool) -> None:
        with self._lock:
            self.crashed = crashed

    def set_delay(self, delay_ms: int) -> None:
        with self._lock:
            self.delay_ms = max(0, delay_ms)

    def set_partition(self, blocked_peers: list[str]) -> None:
        with self._lock:
            self.isolated_peers = set(blocked_peers)

    def heal_all(self) -> None:
        with self._lock:
            self.crashed = False
            self.delay_ms = 0
            self.isolated_peers.clear()

    def can_communicate_with(self, peer_id: str) -> bool:
        with self._lock:
            return (not self.crashed) and (peer_id not in self.isolated_peers)

    def apply_network_delay(self) -> None:
        with self._lock:
            d = self.delay_ms
        if d > 0:
            time.sleep(d / 1000.0)

    def status(self) -> dict:
        with self._lock:
            return {
                "node_id": self.node_id,
                "crashed": self.crashed,
                "delay_ms": self.delay_ms,
                "isolated_peers": sorted(self.isolated_peers),
            }