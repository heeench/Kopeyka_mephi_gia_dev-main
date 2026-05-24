#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"
EMAIL="smoke$(date +%s)@example.com"
PASSWORD="strong-pass-123"
PHONE_SUFFIX="$(date +%s | tail -c 11)"
PHONE="+7${PHONE_SUFFIX}"

echo "Register: $EMAIL"
REGISTER_RESPONSE=$(curl -sS -X POST "$BASE_URL/auth/register" \
  -H "Content-Type: application/json" \
  -d "{\"first_name\":\"Smoke\",\"last_name\":\"Test\",\"company_name\":\"Smoke Studio\",\"email\":\"$EMAIL\",\"phone\":\"$PHONE\",\"password\":\"$PASSWORD\"}")
echo "$REGISTER_RESPONSE"

VERIFY_CODE=$(echo "$REGISTER_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["debug_code"])')

echo "Confirm email verification"
VERIFY_RESPONSE=$(curl -sS -X POST "$BASE_URL/auth/email/verify/confirm" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"code\":\"$VERIFY_CODE\"}")
echo "$VERIFY_RESPONSE"

TOKEN=$(echo "$VERIFY_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

echo "Session"
curl -sS "$BASE_URL/auth/session" \
  -H "Authorization: Bearer $TOKEN"
echo

echo "Create client"
CLIENT_RESPONSE=$(curl -sS -X POST "$BASE_URL/clients" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"first_name":"Anna","last_name":"Smirnova","phone":"+79993334455","telegram":"@anna"}')
echo "$CLIENT_RESPONSE"

CLIENT_ID=$(echo "$CLIENT_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["client"]["id"])')

echo "List clients"
curl -sS "$BASE_URL/clients?q=ann" \
  -H "Authorization: Bearer $TOKEN"
echo

echo "Delete client"
curl -i -sS -X DELETE "$BASE_URL/clients/$CLIENT_ID" \
  -H "Authorization: Bearer $TOKEN"
echo
