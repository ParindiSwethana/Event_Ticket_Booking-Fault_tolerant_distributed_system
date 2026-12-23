"""Role 2: replicated log and commit index."""
import threading
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional


@dataclass(frozen=True)
class LogEntry:
    index: int
    term: int
    command: dict

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "LogEntry":
        return cls(index=int(data["index"]), term=int(data["term"]), command=dict(data["command"]))


class RaftLog:
    """Append-only replicated log with majority commit advancement."""

    def __init__(self) -> None:
        self._entries: List[LogEntry] = []
        self._commit_index: int = -1
        self._lock = threading.Lock()

    @property
    def last_index(self) -> int:
        with self._lock:
            return len(self._entries) - 1

    @property
    def last_term(self) -> int:
        with self._lock:
            return self._entries[-1].term if self._entries else 0

    @property
    def commit_index(self) -> int:
        with self._lock:
            return self._commit_index

    @property
    def length(self) -> int:
        with self._lock:
            return len(self._entries)

    def export_entries(self) -> List[dict]:
        """All log entries as plain dicts (used by /internal/log for catch-up)."""
        with self._lock:
            return [e.to_dict() for e in self._entries]

    def append_leader_entry(self, term: int, command: dict) -> LogEntry:
        with self._lock:
            entry = LogEntry(index=len(self._entries), term=term, command=command)
            self._entries.append(entry)
            return entry