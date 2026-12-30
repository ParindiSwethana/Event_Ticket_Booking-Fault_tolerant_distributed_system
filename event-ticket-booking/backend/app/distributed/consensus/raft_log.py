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
    def append_entries(
        self,
        prev_log_index: int,
        prev_log_term: int,
        entries: List[LogEntry],
        leader_commit: int,
    ) -> bool:
        """Handles AppendEntries consistency check, conflict truncation, and commit advancement."""
        # Entries arrive over HTTP as dicts; accept both dicts and LogEntry objects.
        entries = [LogEntry.from_dict(e) if isinstance(e, dict) else e for e in entries]
        with self._lock:
            if prev_log_index >= 0:
                if prev_log_index >= len(self._entries):
                    return False
                if self._entries[prev_log_index].term != prev_log_term:
                    return False

            insert_pos = prev_log_index + 1
            for offset, entry in enumerate(entries):
                idx = insert_pos + offset
                if idx < len(self._entries):
                    if self._entries[idx].term != entry.term:
                        # Truncate conflicting uncommitted suffix
                        self._entries = self._entries[:idx]
                        self._entries.append(entry)
                else:
                    self._entries.append(entry)

            if leader_commit > self._commit_index:
                self._commit_index = min(leader_commit, len(self._entries) - 1)
            return True

    def advance_commit_index(self, current_term: int, match_indices: Dict[str, int], cluster_size: int) -> int:
        """Advances commit_index to the highest index replicated on a majority in current_term."""
        with self._lock:
            majority = (cluster_size // 2) + 1
            for n in range(len(self._entries) - 1, self._commit_index, -1):
                if self._entries[n].term != current_term:
                    continue
                replicated_count = 1 + sum(1 for m_idx in match_indices.values() if m_idx >= n)
                if replicated_count >= majority:
                    self._commit_index = n
                    break
            return self._commit_index

    def get_entries_from(self, start_index: int) -> List[LogEntry]:
        with self._lock:
            if start_index < 0:
                start_index = 0
            return list(self._entries[start_index:])

    def get_committed_entries(self) -> List[LogEntry]:
        with self._lock:
            if self._commit_index < 0:
                return []
            return list(self._entries[: self._commit_index + 1])

    def get_entry(self, index: int) -> Optional[LogEntry]:
        with self._lock:
            if 0 <= index < len(self._entries):
                return self._entries[index]
            return None    