"""Role 3: failure detection."""
import threading
import time
from enum import Enum
from typing import Dict, List, Optional


class PeerHealth(str, Enum):
    ALIVE = "ALIVE"
    SUSPECTED = "SUSPECTED"
    DEAD = "DEAD"


class FailureDetector:
    """Tracks peer heartbeats, marks SUSPECTED/DEAD nodes, and measures detection/failover time."""

    def __init__(
        self,
        node_id: str,
        peers: List[str],
        suspect_timeout: float = 1.5,
        dead_timeout: float = 3.5,
    ) -> None:
        self.node_id = node_id
        self.peers = [p for p in peers if p != node_id]
        self.suspect_timeout = suspect_timeout
        self.dead_timeout = dead_timeout

        now = time.monotonic()
        self._last_seen: Dict[str, float] = {p: now for p in self.peers}
        self._status: Dict[str, PeerHealth] = {p: PeerHealth.ALIVE for p in self.peers}
        self._failure_detected_at: Dict[str, float] = {}
        self.last_detection_latency_ms: Optional[float] = None
        self.last_failover_latency_ms: Optional[float] = None
        self._lock = threading.Lock()

    def record_peer_heartbeat(self, peer_id: str) -> None:
        with self._lock:
            self._last_seen[peer_id] = time.monotonic()
            self._status[peer_id] = PeerHealth.ALIVE
            self._failure_detected_at.pop(peer_id, None)

    def evaluate_peers(self) -> Dict[str, PeerHealth]:
        now = time.monotonic()
        with self._lock:
            for peer_id in self.peers:
                elapsed = now - self._last_seen.get(peer_id, now)
                prev = self._status.get(peer_id, PeerHealth.ALIVE)
                if elapsed >= self.dead_timeout:
                    if prev != PeerHealth.DEAD:
                        self._status[peer_id] = PeerHealth.DEAD
                        self._failure_detected_at[peer_id] = now
                        self.last_detection_latency_ms = round(elapsed * 1000.0, 2)
                elif elapsed >= self.suspect_timeout:
                    if prev == PeerHealth.ALIVE:
                        self._status[peer_id] = PeerHealth.SUSPECTED
            return dict(self._status)

    def record_failover_completed(self, failed_peer_id: str) -> Optional[float]:
        with self._lock:
            t_fail = self._failure_detected_at.get(failed_peer_id)
            if t_fail is not None:
                self.last_failover_latency_ms = round((time.monotonic() - t_fail) * 1000.0, 2)
                return self.last_failover_latency_ms
            return None

    def get_health_report(self) -> dict:
        statuses = self.evaluate_peers()
        with self._lock:
            return {
                "peers": {k: v.value for k, v in statuses.items()},
                "last_detection_latency_ms": self.last_detection_latency_ms,
                "last_failover_latency_ms": self.last_failover_latency_ms,
            }