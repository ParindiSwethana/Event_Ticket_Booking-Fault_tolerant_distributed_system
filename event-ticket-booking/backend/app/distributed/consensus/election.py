"""Role 2: leader election (Raft-style terms and votes)."""
from enum import Enum


class NodeRole(str, Enum):
    FOLLOWER = "FOLLOWER"
    CANDIDATE = "CANDIDATE"
    LEADER = "LEADER"

  

class RaftElectionManager:

    def __init__(self, node_id, peers, raft_log):
        self.node_id = node_id
        self.peers = [p for p in peers if p != node_id]
        self.raft_log = raft_log

        self.current_term = 0
        self.voted_for = None
        self.role = NodeRole.FOLLOWER
        self.leader_id = None
        self.votes_received = set()

       