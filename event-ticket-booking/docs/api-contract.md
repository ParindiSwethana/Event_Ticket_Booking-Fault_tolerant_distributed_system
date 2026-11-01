# API contract (frontend <-> every node)

| Method | Path | Body / response |
|---|---|---|
| GET | /api/events | `[{id,name,date,venue,description}]` |
| POST | /api/events | `{name,date,venue}` |
| GET | /api/events/{id}/seats | `[{id,row,price,status:"available"|"booked"}]` |
| GET | /api/bookings?user_id= | `[{booking_id,user_id,event_id,seat_id,status}]` |
| POST | /api/bookings | `{request_id,user_id,event_id,seat_id}` -> booking |
| DELETE | /api/bookings/{booking_id} | `{}` |
| GET | /api/stats | `{total,confirmed,cancelled,trend?:{total,confirmed,cancelled}}` |
| GET | /api/cluster/state | `{node_id,role,term,lamport,commit_index,clock_skew_ms,group}` |
| GET | /api/cluster/logs?limit= | `[{time,node_id,event,lamport}]` (this node only) |
| POST | /api/faults/{stop,restart,skew,partition,heal,delay,drop} | `{skew_ms}`, `{delay_ms}`, `{drop_percent}` or `{}` |

- Status values: `PENDING`, `CONFIRMED`, `CANCELLED`.
- Follower receiving a write: HTTP 409 `{message:"not_leader", leader_url}`. `leader_url` must be reachable from the browser (localhost:800x, not node1:8000).
- Seat already taken: HTTP 409 `{message}` without `leader_url`.
- No majority: HTTP 503 `{message}`.
- The same `request_id` must always return the same booking.
- `stop` is a soft stop: the node ignores clients and peers (including state requests) but still accepts `/api/faults/*`, so the dashboard can restart it. For a real crash use `docker compose kill node1`.
- `partition` and `heal` are sent to the selected node only; that node must tell its peers (or block both directions itself).
