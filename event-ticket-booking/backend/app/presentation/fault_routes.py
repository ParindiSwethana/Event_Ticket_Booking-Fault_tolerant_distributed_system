from fastapi import APIRouter, Request

router = APIRouter(prefix="/faults", tags=["Faults"])


@router.post("/clock-skew")
def inject_clock_skew(payload: dict, request: Request):
    clock_sync = request.app.state.clock_sync
    clock_sync.inject_skew(float(payload.get("skew_seconds", 0.0)))
    return {"clock": clock_sync.get_status()}


@router.post("/clock-sync")
def trigger_berkeley_sync(request: Request):
    svc = request.app.state.booking_service
    peer_times = {}
    for peer_id in svc.rpc_client.peer_urls:
        status = svc.rpc_client.get(peer_id, "/cluster/status")
        if status and "clock" in status:
            peer_times[peer_id] = status["clock"]["raw_time"]
    avg_time, adjustments = svc.clock_sync.compute_berkeley_adjustments(peer_times)
    return {"average_time": avg_time, "adjustments": adjustments, "clock": svc.clock_sync.get_status()}


@router.post("/partition")
def set_partition(payload: dict, request: Request):
    fi = request.app.state.fault_injector
    fi.set_partition(payload.get("blocked_peers", []))
    return {"faults": fi.status()}


@router.post("/crash")
def set_crash(payload: dict, request: Request):
    svc = request.app.state.booking_service
    fi = request.app.state.fault_injector
    crashed = bool(payload.get("crashed", True))
    fi.set_crashed(crashed)
    if crashed:
        with svc.election._lock:
            svc.election.role = svc.election.role.FOLLOWER
            svc.election.leader_id = None
    else:
        # Restarted node catches up missed bookings from active peer
        for peer_id in svc.rpc_client.peer_urls:
            log_data = svc.rpc_client.get(peer_id, "/internal/log")
            if log_data and log_data.get("entries"):
                svc.recovery.catch_up_from_leader(
                    leader_entries=log_data["entries"],
                    leader_commit=log_data.get("commit_index", -1),
                    apply_command_fn=svc.apply_committed_command,
                )
                break
    return {"faults": fi.status()}


@router.post("/delay")
def set_delay(payload: dict, request: Request):
    fi = request.app.state.fault_injector
    fi.set_delay(int(payload.get("delay_ms", 0)))
    return {"faults": fi.status()}


@router.post("/heal")
def heal_all(request: Request):
    fi = request.app.state.fault_injector
    fi.heal_all()
    return {"faults": fi.status()}