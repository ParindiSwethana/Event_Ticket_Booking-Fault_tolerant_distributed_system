"""Role 2: leader election (Raft-style terms and votes)."""
from enum import Enum


class NodeRole(str, Enum):
    FOLLOWER = "FOLLOWER"
    CANDIDATE = "CANDIDATE"
    LEADER = "LEADER"

  

