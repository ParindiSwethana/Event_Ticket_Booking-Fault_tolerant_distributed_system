#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. Stopping follower container node-3 ==="
docker stop node-3

echo "=== 2. Creating bookings while node-3 is offline ==="
curl -s -X POST "http://localhost:8001/bookings" \
  -H "Content-Type: application/json" \
  -d '{"booking_id": "BK-OFFLINE-1", "user_id": "user_charlie", "seats": ["B1"]}' | python3 -m json.tool

curl -s -X POST "http://localhost:8001/bookings" \
  -H "Content-Type: application/json" \
  -d '{"booking_id": "BK-OFFLINE-2", "user_id": "user_dana", "seats": ["B2"]}' | python3 -m json.tool

echo "=== 3. Restarting node-3 and allowing state catch-up ==="
docker start node-3
sleep 3

echo "=== 4. Verifying node-3 caught up with B1 and B2 ==="
curl -s "http://localhost:8003/bookings" | python3 -m json.tool