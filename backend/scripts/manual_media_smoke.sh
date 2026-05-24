#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:8000}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

json_get() {
  local json="$1"
  local expr="$2"
  printf '%s' "$json" | python3 -c "import json,sys; print(json.load(sys.stdin)$expr)"
}

auth_token="${MEDIA_SMOKE_TOKEN:-}"
email="${MEDIA_SMOKE_EMAIL:-}"
password="${MEDIA_SMOKE_PASSWORD:-strong-pass-123}"

if [[ -z "$auth_token" && -n "$email" ]]; then
  echo "Login with provided MEDIA_SMOKE_EMAIL"
  login_response="$(curl -sS -X POST "$BASE_URL/auth/login" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"$email\",\"password\":\"$password\"}")"
  auth_token="$(json_get "$login_response" "['access_token']")"
fi

if [[ -z "$auth_token" ]]; then
  email="media_smoke_$(date +%s)@example.com"
  phone="+7$(date +%s | tail -c 11)"
  password="strong-pass-123"
  echo "Register test account: $email"
  register_response="$(curl -sS -X POST "$BASE_URL/auth/register" \
    -H "Content-Type: application/json" \
    -d "{\"first_name\":\"Media\",\"last_name\":\"Smoke\",\"company_name\":\"Media Studio\",\"email\":\"$email\",\"phone\":\"$phone\",\"password\":\"$password\"}")"
  verify_code="$(json_get "$register_response" "['debug_code']")"
  verify_response="$(curl -sS -X POST "$BASE_URL/auth/email/verify/confirm" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"$email\",\"code\":\"$verify_code\"}")"
  auth_token="$(json_get "$verify_response" "['access_token']")"
fi

echo "Create presigned upload URL"
presign_response="$(curl -sS -X POST "$BASE_URL/media/presign" \
  -H "Authorization: Bearer $auth_token" \
  -H "Content-Type: application/json" \
  -d '{"filename":"car-front.jpg","content_type":"image/jpeg","size_bytes":128}')"

upload_url="$(json_get "$presign_response" "['upload_url']")"
file_url="$(json_get "$presign_response" "['file_url']")"
object_key="$(json_get "$presign_response" "['object_key']")"
content_type="$(json_get "$presign_response" "['headers']['Content-Type']")"

echo -n "fake-jpeg-content" > "$TMP_DIR/car-front.jpg"

echo "Upload file to storage"
upload_status="$(curl -sS -o /dev/null -w "%{http_code}" -X PUT "$upload_url" \
  -H "Content-Type: $content_type" \
  --data-binary @"$TMP_DIR/car-front.jpg")"

if [[ "$upload_status" != "200" ]]; then
  echo "Upload failed with HTTP $upload_status"
  exit 1
fi

echo "OK"
echo "object_key: $object_key"
echo "file_url: $file_url"
