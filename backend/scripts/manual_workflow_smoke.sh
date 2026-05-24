#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"
EMAIL="workflow$(date +%s)@example.com"
PASSWORD="strong-pass-123"
WORKER_TOKEN="${RESTYLE_WORKER_TOKEN:-worker-dev-token}"
PHONE_SUFFIX="$(date +%s | tail -c 11)"
PHONE="+7${PHONE_SUFFIX}"

echo "1) Register"
REGISTER_RESPONSE=$(curl -sS -X POST "$BASE_URL/auth/register" \
  -H "Content-Type: application/json" \
  -d "{\"first_name\":\"Flow\",\"last_name\":\"Owner\",\"company_name\":\"Flow Studio\",\"email\":\"$EMAIL\",\"phone\":\"$PHONE\",\"password\":\"$PASSWORD\"}")
echo "$REGISTER_RESPONSE"
ACCOUNT_ID=$(echo "$REGISTER_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["account"]["id"])')
VERIFY_CODE=$(echo "$REGISTER_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["debug_code"])')

echo "2) Confirm email verification"
VERIFY_RESPONSE=$(curl -sS -X POST "$BASE_URL/auth/email/verify/confirm" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"code\":\"$VERIFY_CODE\"}")
echo "$VERIFY_RESPONSE"
TOKEN=$(echo "$VERIFY_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

echo "3) Create client"
CLIENT_RESPONSE=$(curl -sS -X POST "$BASE_URL/clients" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"first_name":"Workflow","last_name":"Client","phone":"+79991112233","telegram":"@workflow_client"}')
echo "$CLIENT_RESPONSE"
CLIENT_ID=$(echo "$CLIENT_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["client"]["id"])')

echo "4) Create generation job (workflow only, no image engine call)"
GEN_RESPONSE=$(curl -sS -X POST "$BASE_URL/generations" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"client_id\":\"$CLIENT_ID\",\"prompt\":\"Matte black with red accents\",\"photo_urls\":[\"/uploads/demo-1.jpg\"]}")
echo "$GEN_RESPONSE"
GEN_ID=$(echo "$GEN_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["generation"]["id"])')

echo "5) Poll generation"
curl -sS "$BASE_URL/generations/$GEN_ID" \
  -H "Authorization: Bearer $TOKEN"
echo

echo "6) Worker update -> processing"
curl -sS -X PATCH "$BASE_URL/generations/$GEN_ID/status" \
  -H "X-Worker-Token: $WORKER_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"account_id\":\"$ACCOUNT_ID\",\"status\":\"processing\"}"
echo

echo "7) Worker update -> failed"
curl -sS -X PATCH "$BASE_URL/generations/$GEN_ID/status" \
  -H "X-Worker-Token: $WORKER_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"account_id\":\"$ACCOUNT_ID\",\"status\":\"failed\",\"error_message\":\"Engine timeout\"}"
echo

echo "8) Retry failed generation"
RETRY_RESPONSE=$(curl -sS -X POST "$BASE_URL/generations/$GEN_ID/retry" \
  -H "Authorization: Bearer $TOKEN")
echo "$RETRY_RESPONSE"
RETRY_ID=$(echo "$RETRY_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["generation"]["id"])')

echo "9) Worker update retry -> processing"
curl -sS -X PATCH "$BASE_URL/generations/$RETRY_ID/status" \
  -H "X-Worker-Token: $WORKER_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"account_id\":\"$ACCOUNT_ID\",\"status\":\"processing\"}"
echo

echo "10) Worker update retry -> success"
curl -sS -X PATCH "$BASE_URL/generations/$RETRY_ID/status" \
  -H "X-Worker-Token: $WORKER_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"account_id\":\"$ACCOUNT_ID\",\"status\":\"success\",\"result_url\":\"/api/images/demo-result.png\"}"
echo

echo "11) Client history"
curl -sS "$BASE_URL/clients/$CLIENT_ID/history" \
  -H "Authorization: Bearer $TOKEN"
echo
