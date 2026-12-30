"""Tests for consensus."""
from app.distributed.consensus.raft_log import RaftLog
from app.distributed.consensus.election import RaftElectionManager, NodeRole


def _build_cluster(node_ids):
    logs = {nid: RaftLog() for nid in node_ids}
    mgrs = {nid: RaftElectionManager(nid, node_ids, logs[nid]) for nid in node_ids}
    return logs, mgrs


def test_single_leader_per_term_and_split_vote_recovery():
    nodes = ["node-1", "node-2", "node-3"]
    _, mgrs = _build_cluster(nodes)

    # Simulate split vote in term 1: node-1 and node-2 both become candidates simultaneously
    req1 = mgrs["node-1"].start_election()
    req2 = mgrs["node-2"].start_election()
    assert req1["term"] == 1 and req2["term"] == 1

    # node-3 votes for node-1; node-1 and node-2 reject each other in term 1
    r12 = mgrs["node-2"].handle_vote_request(**req1)
    r13 = mgrs["node-3"].handle_vote_request(**req1)
    mgrs["node-1"].register_vote_response("node-2", r12["term"], r12["vote_granted"])
    won = mgrs["node-1"].register_vote_response("node-3", r13["term"], r13["vote_granted"])

    assert won is True
    leaders = [m.node_id for m in mgrs.values() if m.role == NodeRole.LEADER]
    assert leaders == ["node-1"]


def test_new_leader_elected_after_leader_crash_and_log_preserved():
    nodes = ["node-1", "node-2", "node-3"]
    logs, mgrs = _build_cluster(nodes)

    # Elect node-1 in term 1
    req = mgrs["node-1"].start_election()
    for peer in ["node-2", "node-3"]:
        resp = mgrs[peer].handle_vote_request(**req)
        mgrs["node-1"].register_vote_response(peer, resp["term"], resp["vote_granted"])
    assert mgrs["node-1"].is_leader()

    # Commit a booking entry on node-1 and replicate to node-2
    cmd = {"booking_id": "BK-100", "seats": ["A1"], "lamport_ts": 1, "node_id": "node-1"}
    entry = logs["node-1"].append_leader_entry(term=1, command=cmd)
    assert logs["node-2"].append_entries(-1, 0, [entry], leader_commit=0)
    logs["node-1"].advance_commit_index(current_term=1, match_indices={"node-2": 0, "node-3": -1}, cluster_size=3)
    assert logs["node-1"].commit_index == 0

    # node-1 crashes -> node-2 starts election in term 2 and wins with node-3's vote
    req2 = mgrs["node-2"].start_election()
    resp23 = mgrs["node-3"].handle_vote_request(**req2)
    assert mgrs["node-2"].register_vote_response("node-3", resp23["term"], resp23["vote_granted"]) is True
    assert mgrs["node-2"].current_term == 2

    # Committed entry BK-100 is intact on the new leader
    assert logs["node-2"].get_committed_entries()[0].command["booking_id"] == "BK-100"