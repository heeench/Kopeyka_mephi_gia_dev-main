#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"
EMAIL="session$(date +%s)@example.com"
PASSWORD="strong-pass-123"
PHONE_SUFFIX="$(date +%s | tail -c 11)"
PHONE="+7${PHONE_SUFFIX}"

echo "Register: $EMAIL"
REGISTER_RESPONSE=$(curl -sS -X POST "$BASE_URL/auth/register" \
  -H "Content-Type: application/json" \
  -d "{\"first_name\":\"Session\",\"last_name\":\"Smoke\",\"company_name\":\"Session Studio\",\"email\":\"$EMAIL\",\"phone\":\"$PHONE\",\"password\":\"$PASSWORD\"}")
echo "$REGISTER_RESPONSE"

VERIFY_CODE=$(echo "$REGISTER_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["debug_code"])')

echo
echo "Confirm email verification"
VERIFY_RESPONSE=$(curl -sS -X POST "$BASE_URL/auth/email/verify/confirm" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"code\":\"$VERIFY_CODE\"}")
echo "$VERIFY_RESPONSE"

TOKEN=$(echo "$VERIFY_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

echo
echo "Session after register"
curl -sS "$BASE_URL/auth/session" \
  -H "Authorization: Bearer $TOKEN"
echo

echo
echo "Login again"
LOGIN_RESPONSE=$(curl -sS -X POST "$BASE_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}")
echo "$LOGIN_RESPONSE"

LOGIN_TOKEN=$(echo "$LOGIN_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

echo
echo "Session restore after reload"
curl -sS "$BASE_URL/auth/session" \
  -H "Authorization: Bearer $LOGIN_TOKEN"
echo

echo
echo "Logout"
curl -sS -X POST "$BASE_URL/auth/logout" \
  -H "Authorization: Bearer $LOGIN_TOKEN"
echo

echo
echo "Session after logout (expected 401)"
curl -i -sS "$BASE_URL/auth/session" \
  -H "Authorization: Bearer $LOGIN_TOKEN"
echo
