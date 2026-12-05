import asyncio
import httpx
from typing import List, Dict, Any, Tuple
from app.distributed.replication.consistency import ConsistencyManager


class Replicator:
    """
    Quorum-based Primary-Backup replicator.
    Propagates state updates from the Leader to follower replicas.
    """

    def __init__(self, node_id: str, peer_urls: List[str], consistency_manager: ConsistencyManager):
        self.node_id = node_id
        self.peer_urls = peer_urls
        self.consistency = consistency_manager
        self.local_state: Dict[str, Dict[str, Any]] = {}  # seat_id -> booking_record
        self.replication_log: List[Dict[str, Any]] = []

    async def _send_to_peer(self, client: httpx.AsyncClient, peer_url: str, payload: Dict[str, Any]) -> bool:
        """Sends a single replication RPC to a follower node."""
        try:
            response = await client.post(f"{peer_url}/internal/replicate", json=payload, timeout=1.5)
            return response.status_code == 200
        except Exception:
            return False

    async def replicate_booking(
        self,
        booking: Dict[str, Any],
        is_leader: bool
    ) -> Tuple[bool, int, str]:
        """
        Replicates a booking across the cluster and waits for Quorum ACK.
        Returns: (success: bool, status_code: int, message: str)
        """
        seat_id = booking["seat_id"]

        # 1. Verify leader status and conflict rules locally first
        allowed, reason = self.consistency.validate_seat_booking(seat_id, self.local_state, booking)
        if not allowed:
            return False, 409, reason

        # 2. Broadcast replication request to all peers concurrently
        async with httpx.AsyncClient() as client:
            tasks = [self._send_to_peer(client, url, booking) for url in self.peer_urls]
            results = await asyncio.gather(*tasks)

        ack_count = sum(1 for ok in results if ok)

        # 3. Verify quorum (leader + acknowledging followers >= majority)
        can_commit, msg = self.consistency.can_serve_write(is_leader=is_leader, active_peers=ack_count)
        if not can_commit:
            return False, 503, msg

        # 4. Commit locally once majority acknowledges
        self.local_state[seat_id] = booking
        self.replication_log.append(booking)
        return True, 201, f"Booking confirmed and replicated to {ack_count + 1} nodes."

    def apply_replicated_entry(self, booking: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Called on Follower nodes when receiving /internal/replicate from the Leader.
        """
        seat_id = booking["seat_id"]
        allowed, reason = self.consistency.validate_seat_booking(seat_id, self.local_state, booking)
        if not allowed:
            return False, reason

        self.local_state[seat_id] = booking
        self.replication_log.append(booking)
        return True, "Replicated successfully"

    def get_seat_status(self, seat_id: str, is_leader: bool, active_peers: int) -> Tuple[int, Dict[str, Any]]:
        """
        Serves strongly consistent reads by verifying quorum before returning seat state.
        """
        can_read, reason = self.consistency.can_serve_read(is_leader=is_leader, active_peers=active_peers)
        if not can_read:
            return 503, {"error": reason}

        booking = self.local_state.get(seat_id)
        if booking:
            return 200, {"seat_id": seat_id, "status": "BOOKED", "booking": booking}
        return 200, {"seat_id": seat_id, "status": "AVAILABLE"}