import threading
from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class EventTimestamp:
    lamport: int
    node_id: str

    def sort_key(self) -> Tuple[int, str]:
        return (self.lamport, self.node_id)

    def __lt__(self, other: "EventTimestamp") -> bool:
        return self.sort_key() < other.sort_key()


class LamportClock:
    def __init__(self, node_id: str, initial_time: int = 0) -> None:
        self.node_id = node_id
        self._time = initial_time
        self._lock = threading.Lock()

    @property
    def current_time(self) -> int:
        with self._lock:
            return self._time

    def tick(self) -> EventTimestamp:
        with self._lock:
            self._time += 1
            return EventTimestamp(lamport=self._time, node_id=self.node_id)

    def send_event(self) -> EventTimestamp:
        return self.tick()

    def receive_event(self, received_timestamp: int) -> EventTimestamp:
        with self._lock:
            self._time = max(self._time, received_timestamp) + 1
            return EventTimestamp(lamport=self._time, node_id=self.node_id)