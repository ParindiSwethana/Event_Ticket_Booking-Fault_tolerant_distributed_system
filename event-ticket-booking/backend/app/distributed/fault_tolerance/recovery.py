from typing import Callable, List
from app.distributed.consensus.raft_log import LogEntry, RaftLog


class RecoveryManager:
    """Rebuilds local state and catches up missed log entries when a node restarts."""

    def __init__(self, node_id: str, raft_log: RaftLog) -> None:
        self.node_id = node_id
        self.raft_log = raft_log
        self.recovering: bool = False
        self.recovered_entries_count: int = 0

    def catch_up_from_leader(
        self,
        leader_entries: List[dict],
        leader_commit: int,
        apply_command_fn: Callable[[dict], None],
    ) -> dict:
        """Applies missing log entries from leader snapshot/log before rejoining traffic."""
        self.recovering = True
        applied = 0
        try:
            prev_applied = self.raft_log.commit_index
            parsed = [LogEntry.from_dict(e) for e in leader_entries]
            if parsed:
                self.raft_log.append_entries(
                    prev_log_index=-1,
                    prev_log_term=0,
                    entries=parsed,
                    leader_commit=leader_commit,
                )

            for idx in range(prev_applied + 1, self.raft_log.commit_index + 1):
                entry = self.raft_log.get_entry(idx)
                if entry is not None:
                    apply_command_fn(entry.command)
                    applied += 1

            self.recovered_entries_count += applied
            return {
                "node_id": self.node_id,
                "status": "RECOVERED",
                "entries_caught_up": applied,
                "commit_index": self.raft_log.commit_index,
            }
        finally:
            self.recovering = False