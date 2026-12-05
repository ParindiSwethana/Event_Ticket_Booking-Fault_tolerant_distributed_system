import time
import pytest
from app.distributed.time_ordering.lamport_clock import LamportClock
from app.distributed.time_ordering.clock_sync import PhysicalClockSync
from app.application.booking_service import BookingService


def test_events_ordered_correctly_despite_severe_clock_skew():
    """Proves Lamport ordering prevents a skewed-clock node from overwriting an earlier booking."""
    c1, s1 = LamportClock("node-1"), PhysicalClockSync("node-1", initial_skew_seconds=0.0)
    c2, s2 = LamportClock("node-2"), PhysicalClockSync("node-2", initial_skew_seconds=-30.0)  # 30s behind

    svc1 = BookingService("node-1", c1, s1, use_logical_ordering=True)
    svc2 = BookingService("node-2", c2, s2, use_logical_ordering=True)

    # 1. Alice books seat A1 on node-1 first (Lamport = 1)
    res1 = svc1.create_booking("BK-1", "alice", ["A1"])
    assert res1["status"] == "confirmed"

    # 2. node-1 replicates to node-2 -> node-2's Lamport clock advances to max(0, 2) + 1 = 3
    repl_msg = svc1.prepare_replication_message(res1["record"])
    svc2.receive_replication_message(repl_msg)

    # 3. Bob later tries to book seat A1 on node-2 (whose raw clock is still 30s in the past!)
    res2 = svc2.create_booking("BK-2", "bob", ["A1"])
    assert res2["status"] == "conflict"
    assert svc2.booked_seats["A1"]["user_id"] == "alice"


def test_failure_without_clock_mechanism():
    """Demonstrates what goes wrong when relying on raw wall-clock time under skew."""
    c1, s1 = LamportClock("node-1"), PhysicalClockSync("node-1", initial_skew_seconds=0.0)
    c2, s2 = LamportClock("node-2"), PhysicalClockSync("node-2", initial_skew_seconds=-30.0)

    # Disable logical ordering -> falls back to raw_ts
    svc1 = BookingService("node-1", c1, s1, use_logical_ordering=False)
    svc2 = BookingService("node-2", c2, s2, use_logical_ordering=False)

    res1 = svc1.create_booking("BK-1", "alice", ["A1"])
    svc2.receive_replication_message(svc1.prepare_replication_message(res1["record"]))

    # Because node-2's raw clock is 30s behind, Bob's LATER booking appears "earlier" and overwrites Alice!
    res2 = svc2.create_booking("BK-2", "bob", ["A1"])
    assert res2["status"] == "confirmed"
    assert svc2.booked_seats["A1"]["user_id"] == "bob"  # Silent overwrite / broken invariant


def test_berkeley_sync_and_overhead_measurement():
    """Measures synchronization accuracy plus message and latency overhead."""
    leader_sync = PhysicalClockSync("node-1", initial_skew_seconds=0.0)
    peer2_sync = PhysicalClockSync("node-2", initial_skew_seconds=-10.0)
    peer3_sync = PhysicalClockSync("node-3", initial_skew_seconds=+4.0)

    peer_times = {
        "node-2": peer2_sync.raw_time(),
        "node-3": peer3_sync.raw_time(),
    }

    _, adjustments = leader_sync.compute_berkeley_adjustments(peer_times)
    peer2_sync.apply_offset(adjustments["node-2"])
    peer3_sync.apply_offset(adjustments["node-3"])

    # Clocks converge within 5ms
    assert abs(leader_sync.now() - peer2_sync.now()) < 0.005
    assert abs(leader_sync.now() - peer3_sync.now()) < 0.005

    # Measure Lamport + sync overhead over 1,000 events
    clock = LamportClock("node-1")
    t0 = time.perf_counter()
    for _ in range(1000):
        clock.tick()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    status = leader_sync.get_status()
    print(
        f"\n[Overhead Report] Berkeley messages={status['overhead']['total_messages_sent']}, "
        f"sync_latency={status['overhead']['last_sync_latency_ms']}ms, "
        f"1000_lamport_ticks={elapsed_ms:.3f}ms"
    )
    assert status["overhead"]["total_messages_sent"] == 4  # 2 peers * (1 poll + 1 delta)