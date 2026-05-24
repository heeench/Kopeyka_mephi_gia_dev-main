CREATE TABLE IF NOT EXISTS billing_payments (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    provider_payment_id TEXT,
    status TEXT NOT NULL,
    amount_rub INTEGER NOT NULL,
    currency TEXT NOT NULL DEFAULT 'RUB',
    generations INTEGER NOT NULL,
    plan_code TEXT REFERENCES plans(code) ON DELETE SET NULL,
    description TEXT,
    idempotence_key TEXT NOT NULL UNIQUE,
    confirmation_url TEXT,
    return_url TEXT,
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    provider_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    provider_event JSONB,
    paid_at TIMESTAMPTZ,
    applied_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_billing_payments_provider_payment
    ON billing_payments (provider, provider_payment_id);
CREATE INDEX IF NOT EXISTS idx_billing_payments_account_created
    ON billing_payments (account_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_billing_payments_status
    ON billing_payments (status);
