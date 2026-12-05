#!/usr/bin/env bash
set -e

SEAT="B5"
echo "=== Firing Concurrent Conflicting Bookings for Seat $SEAT ==="

curl -s -w "\nNode1 HTTP Status: %{http_code}\n" -X POST http://localhost:8001/bookings \
  -H "Content-Type: application/json" \
  -d "{\"event_id\": \"evt-1\", \"seat_id\": \"$SEAT\", \"user_id\": \"user_alpha\"}" &

curl -s -w "\nNode2 HTTP Status: %{http_code}\n" -X POST http://localhost:8002/bookings \
  -H "Content-Type: application/json" \
  -d "{\"event_id\": \"evt-1\", \"seat_id\": \"$SEAT\", \"user_id\": \"user_beta\"}" &

wait
echo "=== Conflict Test Complete: Exactly one 201 and one 409 expected ==="