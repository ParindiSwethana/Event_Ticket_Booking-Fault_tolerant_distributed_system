"""Role 2: leader election (Raft-style terms and votes)."""
from enum import Enum


class NodeRole(str, Enum):
    FOLLOWER = "FOLLOWER"
    CANDIDATE = "CANDIDATE"
    LEADER = "LEADER"

if __name__ == "__main__":
    print(NodeRole.FOLLOWER.value)
    print(NodeRole.CANDIDATE.value)
    print(NodeRole.LEADER.value)    

