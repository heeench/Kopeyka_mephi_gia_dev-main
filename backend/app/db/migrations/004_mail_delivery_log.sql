CREATE TABLE IF NOT EXISTS mail_delivery_log (
    id TEXT PRIMARY KEY,
    account_id TEXT REFERENCES accounts(id) ON DELETE SET NULL,
    email TEXT NOT NULL,
    message_type TEXT NOT NULL,
    status TEXT NOT NULL,
    provider TEXT NOT NULL,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    delivered_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_mail_delivery_log_account_id ON mail_delivery_log (account_id);
CREATE INDEX IF NOT EXISTS idx_mail_delivery_log_created_at ON mail_delivery_log (created_at DESC);
