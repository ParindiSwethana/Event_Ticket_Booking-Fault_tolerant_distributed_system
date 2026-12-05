#!/usr/bin/env bash
set -euo pipefail

NODE1_URL="${NODE1_URL:-http://localhost:8001}"
NODE2_URL="${NODE2_URL:-http://localhost:8002}"

echo "=== 1. Injecting -20s clock skew into node-2 ==="
curl -s -X POST "$NODE2_URL/faults/clock-skew" \
  -H "Content-Type: application/json" \
  -d '{"skew_seconds": -20.0}' | jq .

echo "=== 2. Triggering concurrent bookings for seat A1 on node-1 and node-2 ==="
curl -s -X POST "$NODE1_URL/bookings" \
  -H "Content-Type: application/json" \
  -d '{"booking_id": "BK-N1", "user_id": "user_alice", "seats": ["A1"]}' &

curl -s -X POST "$NODE2_URL/bookings" \
  -H "Content-Type: application/json" \
  -d '{"booking_id": "BK-N2", "user_id": "user_bob", "seats": ["A1"]}' &

wait

echo "=== 3. Checking cluster clock & ordering status ==="
curl -s "$NODE1_URL/cluster/status" | jq .
curl -s "$NODE2_URL/cluster/status" | jq .