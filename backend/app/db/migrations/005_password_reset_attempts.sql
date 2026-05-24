ALTER TABLE password_reset_tokens
ADD COLUMN IF NOT EXISTS failed_attempts INTEGER NOT NULL DEFAULT 0;

CREATE INDEX IF NOT EXISTS idx_reset_tokens_account_active_created
ON password_reset_tokens (account_id, created_at DESC)
WHERE used_at IS NULL;
