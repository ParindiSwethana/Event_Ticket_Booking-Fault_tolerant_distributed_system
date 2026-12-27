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

    def record_heartbeat(self, leader_id: str, term: int) -> bool:
        with self._lock:
            if term < self.current_term:
                return False
            if term > self.current_term or self.role != NodeRole.FOLLOWER:
                self.current_term = term
                self.role = NodeRole.FOLLOWER
                self.voted_for = None
            self.leader_id = leader_id
            self.last_heartbeat_at = time.monotonic()
            self.election_timeout = self._random_timeout()
            return True

    def check_election_timeout(self) -> bool:
        """Returns True if election timeout elapsed and this node started a new election."""
        with self._lock:
            if self.role == NodeRole.LEADER:
                return False
            if (time.monotonic() - self.last_heartbeat_at) >= self.election_timeout:
                self._start_election_locked()
                return True
            return False

    def start_election(self) -> dict:
        with self._lock:
            return self._start_election_locked()

    def _start_election_locked(self) -> dict:
        self.current_term += 1
        self.role = NodeRole.CANDIDATE
        self.voted_for = self.node_id
        self.leader_id = None
        self.votes_received = {self.node_id}
        self.last_heartbeat_at = time.monotonic()
        self.election_timeout = self._random_timeout()

        # Single-node cluster wins immediately
        if len(self.votes_received) >= self.quorum_size:
            self.role = NodeRole.LEADER
            self.leader_id = self.node_id

        return {
            "term": self.current_term,
            "candidate_id": self.node_id,
            "last_log_index": self.raft_log.last_index,
            "last_log_term": self.raft_log.last_term,
        }  

    def handle_vote_request(
        self,
        term: int,
        candidate_id: str,
        last_log_index: int,
        last_log_term: int,
    ) -> dict:
        with self._lock:
            if term < self.current_term:
                return {"term": self.current_term, "vote_granted": False}

            if term > self.current_term:
                self.current_term = term
                self.role = NodeRole.FOLLOWER
                self.voted_for = None
                self.leader_id = None

            log_ok = (last_log_term > self.raft_log.last_term) or (
                last_log_term == self.raft_log.last_term
                and last_log_index >= self.raft_log.last_index
            )

            if (self.voted_for is None or self.voted_for == candidate_id) and log_ok:
                self.voted_for = candidate_id
                self.last_heartbeat_at = time.monotonic()
                return {"term": self.current_term, "vote_granted": True}

            return {"term": self.current_term, "vote_granted": False}    

    def register_vote_response(self, voter_id: str, term: int, vote_granted: bool) -> bool:
        """Records a RequestVote reply; returns True if this node just became LEADER."""
        with self._lock:
            if term > self.current_term:
                self.current_term = term
                self.role = NodeRole.FOLLOWER
                self.voted_for = None
                self.leader_id = None
                return False

            if self.role != NodeRole.CANDIDATE or term != self.current_term:
                return False

            if vote_granted:
                self.votes_received.add(voter_id)
                if len(self.votes_received) >= self.quorum_size:
                    self.role = NodeRole.LEADER
                    self.leader_id = self.node_id
                    return True
            return False

    def get_state(self) -> Dict[str, object]:
        with self._lock:
            return {
                "node_id": self.node_id,
                "role": self.role.value,
                "term": self.current_term,
                "leader_id": self.leader_id,
                "voted_for": self.voted_for,
                "commit_index": self.raft_log.commit_index,
                "last_log_index": self.raft_log.last_index,
            }  