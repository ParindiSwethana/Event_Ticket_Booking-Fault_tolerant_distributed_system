import pytest
from unittest.mock import AsyncMock, patch
from app.distributed.replication.consistency import ConsistencyManager, ConsistencyLevel
from app.distributed.replication.replicator import Replicator


@pytest.mark.asyncio
async def test_quorum_replication_succeeds_with_majority():
    cm = ConsistencyManager(node_id="node1", total_nodes=3, level=ConsistencyLevel.STRONG)
    replicator = Replicator(
        node_id="node1",
        peer_urls=["http://node2:8000", "http://node3:8000"],
        consistency_manager=cm
    )

    # Simulate 1 peer ACK + leader = 2/3 (Quorum reached)
    with patch.object(replicator, "_send_to_peer", new=AsyncMock(side_effect=[True, False])):
        booking = {"booking_id": "b1", "seat_id": "A1", "user_id": "alice", "raft_index": 1, "lamport_ts": 10}
        ok, code, msg = await replicator.replicate_booking(booking, is_leader=True)

    assert ok is True
    assert code == 201
    assert "A1" in replicator.local_state


@pytest.mark.asyncio
async def test_partition_minority_rejects_write_and_stale_read():
    cm = ConsistencyManager(node_id="node3", total_nodes=3, level=ConsistencyLevel.STRONG)
    replicator = Replicator(
        node_id="node3",
        peer_urls=["http://node1:8000", "http://node2:8000"],
        consistency_manager=cm
    )

    # Simulate 0 peers reachable (isolated minority node)
    with patch.object(replicator, "_send_to_peer", new=AsyncMock(return_value=False)):
        booking = {"booking_id": "b2", "seat_id": "A2", "user_id": "bob", "raft_index": 2, "lamport_ts": 12}
        ok, code, msg = await replicator.replicate_booking(booking, is_leader=True)

    assert ok is False
    assert code == 503

    read_code, payload = replicator.get_seat_status("A2", is_leader=False, active_peers=0)
    assert read_code == 503


@pytest.mark.asyncio
async def test_concurrent_seat_conflict_resolution():
    cm = ConsistencyManager(node_id="node1", total_nodes=3, level=ConsistencyLevel.STRONG)
    replicator = Replicator(
        node_id="node1",
        peer_urls=["http://node2:8000", "http://node3:8000"],
        consistency_manager=cm
    )

    with patch.object(replicator, "_send_to_peer", new=AsyncMock(return_value=True)):
        first = {"booking_id": "b1", "seat_id": "C3", "user_id": "alice", "raft_index": 1, "lamport_ts": 5}
        second = {"booking_id": "b2", "seat_id": "C3", "user_id": "bob", "raft_index": 2, "lamport_ts": 6}

        ok1, code1, _ = await replicator.replicate_booking(first, is_leader=True)
        ok2, code2, msg2 = await replicator.replicate_booking(second, is_leader=True)

    assert ok1 is True and code1 == 201
    assert ok2 is False and code2 == 409
    assert replicator.local_state["C3"]["user_id"] == "alice"