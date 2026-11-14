#!/usr/bin/env bash
set -e

NETWORK_NAME="event-ticket-booking_default"
ISOLATED_CONTAINER="node3"

echo "=== 1. Creating Network Partition: Isolating $ISOLATED_CONTAINER ==="
docker network disconnect "$NETWORK_NAME" "$ISOLATED_CONTAINER" || true
sleep 2

echo "=== 2. Testing Write on MAJORITY Partition (node1) ==="
curl -s -X POST http://localhost:8001/bookings \
  -H "Content-Type: application/json" \
  -d '{"event_id": "evt-1", "seat_id": "A1", "user_id": "alice"}' | jq .

echo "=== 3. Testing Write on ISOLATED MINORITY Node (node3) ==="
echo "Expected: 503 Service Unavailable / No Quorum rejection"
curl -i -s -X POST http://localhost:8003/bookings \
  -H "Content-Type: application/json" \
  -d '{"event_id": "evt-1", "seat_id": "A2", "user_id": "bob"}'

echo ""
echo "=== 4. Healing Network Partition: Reconnecting $ISOLATED_CONTAINER ==="
docker network connect "$NETWORK_NAME" "$ISOLATED_CONTAINER"
sleep 3

echo "=== 5. Verifying State Convergence on node3 ==="
curl -s http://localhost:8003/bookings | jq .