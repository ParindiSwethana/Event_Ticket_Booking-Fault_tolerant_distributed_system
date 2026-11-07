from enum import Enum
from typing import Dict, Any, Tuple, Optional


class ConsistencyLevel(str, Enum):
    STRONG = "STRONG"      # Requires Leader + Quorum (CP)
    EVENTUAL = "EVENTUAL"  # Allows local reads/writes (AP - used only to contrast/demonstrate conflicts)


class ConsistencyManager:
    """
    Enforces Strong Consistency (CP) and deterministic conflict resolution
    for the distributed ticket-booking system.
    """

    def __init__(self, node_id: str, total_nodes: int = 3, level: ConsistencyLevel = ConsistencyLevel.STRONG):
        self.node_id = node_id
        self.total_nodes = total_nodes
        self.quorum_size = (total_nodes // 2) + 1
        self.level = level

    def has_quorum(self, active_peers: int) -> bool:
        """Checks if this node + reachable peers form a majority."""
        return (active_peers + 1) >= self.quorum_size

    def can_serve_write(self, is_leader: bool, active_peers: int) -> Tuple[bool, str]:
        """
        Determines if a booking write can proceed under Strong Consistency.
        Rejects writes on non-leaders or minority partitions.
        """
        if self.level == ConsistencyLevel.EVENTUAL:
            return True, "Eventual consistency enabled"

        if not is_leader:
            return False, "REJECTED: Node is not the leader. Redirect write to active leader."

        if not self.has_quorum(active_peers):
            return False, (
                f"503 Service Unavailable: Partition detected. "
                f"Active nodes ({active_peers + 1}/{self.total_nodes}) < Quorum ({self.quorum_size})."
            )

        return True, "OK"

    def can_serve_read(self, is_leader: bool, active_peers: int) -> Tuple[bool, str]:
        """
        Prevents stale reads from an isolated follower during a network partition.
        """
        if self.level == ConsistencyLevel.EVENTUAL:
            return True, "OK"

        if not is_leader or not self.has_quorum(active_peers):
            return False, "503 Service Unavailable: Cannot guarantee linearizable read without leader quorum."

        return True, "OK"

    @staticmethod
    def resolve_conflict(existing_booking: Dict[str, Any], incoming_booking: Dict[str, Any]) -> Dict[str, Any]:
        """
        Deterministic tie-breaker when two concurrent requests target the same seat:
        1. Lower Raft log index wins (committed first).
        2. Lower Lamport timestamp wins (causal ordering from Role 1).
        3. Lexicographically smaller node_id wins as final deterministic tie-breaker.
        """
        existing_key = (
            existing_booking.get("raft_index", float("inf")),
            existing_booking.get("lamport_ts", float("inf")),
            existing_booking.get("node_id", "")
        )
        incoming_key = (
            incoming_booking.get("raft_index", float("inf")),
            incoming_booking.get("lamport_ts", float("inf")),
            incoming_booking.get("node_id", "")
        )
        return existing_booking if existing_key <= incoming_key else incoming_booking

    def validate_seat_booking(
        self,
        seat_id: str,
        current_bookings: Dict[str, Dict[str, Any]],
        incoming_booking: Dict[str, Any]
    ) -> Tuple[bool, Optional[str]]:
        """
        Checks if a seat is already booked and resolves conflicts deterministically.
        """
        if seat_id in current_bookings:
            winner = self.resolve_conflict(current_bookings[seat_id], incoming_booking)
            if winner["booking_id"] != incoming_booking["booking_id"]:
                return False, f"409 Conflict: Seat {seat_id} already booked by {winner['user_id']}"
        return True, None