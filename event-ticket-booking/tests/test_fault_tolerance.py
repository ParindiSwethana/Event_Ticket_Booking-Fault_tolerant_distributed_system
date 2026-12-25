import time
from app.distributed.fault_tolerance.heartbeat import FailureDetector, PeerHealth
from app.distributed.fault_tolerance.recovery import RecoveryManager
from app.distributed.consensus.raft_log import RaftLog


def test_failure_detection_timing_and_states():
    detector = FailureDetector("node-1", ["node-1", "node-2"], suspect_timeout=0.05, dead_timeout=0.12)
    assert detector.evaluate_peers()["node-2"] == PeerHealth.ALIVE

    time.sleep(0.06)
    assert detector.evaluate_peers()["node-2"] == PeerHealth.SUSPECTED

    time.sleep(0.07)
    assert detector.evaluate_peers()["node-2"] == PeerHealth.DEAD
    failover_ms = detector.record_failover_completed("node-2")
    assert detector.last_detection_latency_ms is not None and detector.last_detection_latency_ms >= 120.0
    assert failover_ms is not None


def test_restarted_node_catches_up_missed_bookings():
    leader_log = RaftLog()
    e0 = leader_log.append_leader_entry(1, {"booking_id": "BK-1", "seats": ["A1"]})
    e1 = leader_log.append_leader_entry(1, {"booking_id": "BK-2", "seats": ["A2"]})
    leader_log.advance_commit_index(1, {"node-2": 1}, cluster_size=3)

    # Restarted node-3 starts with empty log and replays missed entries
    restarted_log = RaftLog()
    recovery = RecoveryManager("node-3", restarted_log)
    applied_bookings = []

    report = recovery.catch_up_from_leader(
        leader_entries=[e0.to_dict(), e1.to_dict()],
        leader_commit=leader_log.commit_index,
        apply_command_fn=lambda cmd: applied_bookings.append(cmd["booking_id"]),
    )

    assert report["status"] == "RECOVERED"
    assert report["entries_caught_up"] == 2
    assert applied_bookings == ["BK-1", "BK-2"]