from typing import Dict, List, Optional
from app.distributed.time_ordering.lamport_clock import LamportClock, EventTimestamp
from app.distributed.time_ordering.clock_sync import PhysicalClockSync
from app.infrastructure.logger import get_cluster_logger, log_ordered_event


class BookingService:
    def __init__(
        self,
        node_id: str,
        lamport_clock: LamportClock,
        clock_sync: PhysicalClockSync,
        use_logical_ordering: bool = True,
    ) -> None:
        self.node_id = node_id
        self.lamport_clock = lamport_clock
        self.clock_sync = clock_sync
        self.use_logical_ordering = use_logical_ordering
        self.logger = get_cluster_logger(node_id)

        self.booked_seats: Dict[str, dict] = {}
        self.event_log: List[dict] = []

    def create_booking(
        self,
        booking_id: str,
        user_id: str,
        seats: List[str],
        incoming_lamport: Optional[int] = None,
    ) -> dict:
       
        if incoming_lamport is not None:
            ts: EventTimestamp = self.lamport_clock.receive_event(incoming_lamport)
        else:
            ts = self.lamport_clock.tick()

        synced_time = self.clock_sync.now()
        raw_time = self.clock_sync.raw_time()

        record = {
            "booking_id": booking_id,
            "user_id": user_id,
            "seats": seats,
            "node_id": self.node_id,
            "lamport_ts": ts.lamport,
            "synced_ts": synced_time,
            "raw_ts": raw_time,
        }

        conflict = self._apply_with_ordering(record)
        log_ordered_event(
            self.logger,
            self.node_id,
            "BOOKING_CONFLICT_REJECTED" if conflict else "BOOKING_ACCEPTED",
            lamport_ts=ts.lamport,
            synced_ts=synced_time,
            raw_ts=raw_time,
            details=f"booking={booking_id} seats={seats}",
        )

        if conflict:
            return {"status": "conflict", "reason": "Seat already claimed by earlier event", "record": record}
        return {"status": "confirmed", "record": record}

    def prepare_replication_message(self, booking_record: dict) -> dict:
        
        send_ts = self.lamport_clock.send_event()
        return {
            **booking_record,
            "sender_node": self.node_id,
            "msg_lamport_ts": send_ts.lamport,
            "msg_synced_ts": self.clock_sync.now(),
        }

    def receive_replication_message(self, message: dict) -> dict:
        
        sender_lamport = message.get("msg_lamport_ts", message["lamport_ts"])
        local_ts = self.lamport_clock.receive_event(sender_lamport)
        synced_time = self.clock_sync.now()

        conflict = self._apply_with_ordering(message)
        log_ordered_event(
            self.logger,
            self.node_id,
            "REPLICATION_APPLIED",
            lamport_ts=local_ts.lamport,
            synced_ts=synced_time,
            details=f"booking={message['booking_id']} orig_lamport={message['lamport_ts']}",
        )
        return {"status": "replicated", "local_lamport": local_ts.lamport, "conflict": conflict}

    def _apply_with_ordering(self, record: dict) -> bool:
        
        for seat in record["seats"]:
            existing = self.booked_seats.get(seat)
            if existing is not None:
                if self.use_logical_ordering:
                    new_key = (record["lamport_ts"], record["node_id"])
                    old_key = (existing["lamport_ts"], existing["node_id"])
                else:
                    new_key = (record["raw_ts"], record["node_id"])
                    old_key = (existing["raw_ts"], existing["node_id"])

                if new_key >= old_key:
                    return True  # Existing booking happened earlier; reject new one

        for seat in record["seats"]:
            self.booked_seats[seat] = record
        self.event_log.append(record)
        return False