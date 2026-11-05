import threading
import time
from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass
class SyncMetrics:
   
    sync_rounds: int = 0
    total_messages_sent: int = 0
    last_sync_latency_ms: float = 0.0
    last_computed_offset_ms: float = 0.0


class PhysicalClockSync:

    def __init__(self, node_id: str, initial_skew_seconds: float = 0.0) -> None:
        self.node_id = node_id
        self._skew_seconds = initial_skew_seconds
        self._sync_offset_seconds = 0.0
        self._lock = threading.Lock()
        self.metrics = SyncMetrics()

    def raw_time(self) -> float:
        with self._lock:
            return time.time() + self._skew_seconds

    def now(self) -> float:
        with self._lock:
            return time.time() + self._skew_seconds + self._sync_offset_seconds

    def inject_skew(self, skew_seconds: float) -> None:
       
        with self._lock:
            self._skew_seconds = skew_seconds

    def apply_offset(self, offset_seconds: float) -> None:
       
        with self._lock:
            self._sync_offset_seconds += offset_seconds

    def reset(self) -> None:
        
        with self._lock:
            self._skew_seconds = 0.0
            self._sync_offset_seconds = 0.0

    

    def cristian_sync(self, t0_send: float, server_time: float, t1_receive: float) -> float:
       
        rtt = max(0.0, t1_receive - t0_send)
        estimated_server_now = server_time + (rtt / 2.0)
        offset = estimated_server_now - t1_receive

        with self._lock:
            self._sync_offset_seconds += offset
            self.metrics.sync_rounds += 1
            self.metrics.total_messages_sent += 2  # 1 request + 1 response
            self.metrics.last_sync_latency_ms = rtt * 1000.0
            self.metrics.last_computed_offset_ms = offset * 1000.0

        return offset

    

    def compute_berkeley_adjustments(
        self, peer_times: Dict[str, float], max_outlier_seconds: float = 60.0
    ) -> Tuple[float, Dict[str, float]]:
       
        start_perf = time.perf_counter()
        leader_now = self.now()

        all_times: Dict[str, float] = {self.node_id: leader_now}
        for peer_id, peer_ts in peer_times.items():
            if abs(peer_ts - leader_now) <= max_outlier_seconds:
                all_times[peer_id] = peer_ts

        avg_time = sum(all_times.values()) / len(all_times)
        adjustments = {
            nid: (avg_time - ts) for nid, ts in all_times.items()
        }

        # Apply the leader's own adjustment immediately
        leader_delta = adjustments.get(self.node_id, 0.0)
        elapsed_ms = (time.perf_counter() - start_perf) * 1000.0

        with self._lock:
            self._sync_offset_seconds += leader_delta
            self.metrics.sync_rounds += 1
            # 2 messages per peer (poll request + delta push)
            self.metrics.total_messages_sent += len(peer_times) * 2
            self.metrics.last_sync_latency_ms = elapsed_ms
            self.metrics.last_computed_offset_ms = leader_delta * 1000.0

        return avg_time, adjustments

    def get_status(self) -> dict:
        
        with self._lock:
            return {
                "node_id": self.node_id,
                "raw_time": time.time() + self._skew_seconds,
                "synced_time": time.time() + self._skew_seconds + self._sync_offset_seconds,
                "skew_seconds": self._skew_seconds,
                "sync_offset_seconds": self._sync_offset_seconds,
                "overhead": {
                    "sync_rounds": self.metrics.sync_rounds,
                    "total_messages_sent": self.metrics.total_messages_sent,
                    "last_sync_latency_ms": round(self.metrics.last_sync_latency_ms, 4),
                    "last_computed_offset_ms": round(self.metrics.last_computed_offset_ms, 4),
                },
            }