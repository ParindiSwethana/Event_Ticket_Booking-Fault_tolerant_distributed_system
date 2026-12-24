import random
import threading
import time
from enum import Enum
from typing import Dict, List, Optional
from app.distributed.consensus.raft_log import RaftLog


class NodeRole(str, Enum):
    FOLLOWER = "FOLLOWER"
    CANDIDATE = "CANDIDATE"
    LEADER = "LEADER"


class RaftElectionManager:
    """Raft-style leader election with randomized timeouts and term monotonicity."""

    def __init__(
        self,
        node_id: str,
        peers: List[str],
        raft_log: RaftLog,
        timeout_range: tuple[float, float] = (1.5, 3.0),
    ) -> None:
        self.node_id = node_id
        self.peers = [p for p in peers if p != node_id]
        self.raft_log = raft_log
        self.timeout_range = timeout_range

        self.current_term: int = 0
        self.voted_for: Optional[str] = None
        self.role: NodeRole = NodeRole.FOLLOWER
        self.leader_id: Optional[str] = None
        self.votes_received: set[str] = set()

        self.election_timeout: float = self._random_timeout()
        self.last_heartbeat_at: float = time.monotonic()
        self._lock = threading.Lock()

    def _random_timeout(self) -> float:
        return random.uniform(*self.timeout_range)

    @property
    def cluster_size(self) -> int:
        return len(self.peers) + 1

    @property
    def quorum_size(self) -> int:
        return (self.cluster_size // 2) + 1

    def is_leader(self) -> bool:
        with self._lock:
            return self.role == NodeRole.LEADER