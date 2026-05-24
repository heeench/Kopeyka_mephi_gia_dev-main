CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'owner',
    company_name TEXT,
    plan_code TEXT NOT NULL DEFAULT 'trial',
    token_version INTEGER NOT NULL DEFAULT 0,
    email_verified_at TIMESTAMPTZ,
    balance_generations INTEGER NOT NULL DEFAULT 5,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS clients (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    first_name TEXT NOT NULL,
    last_name TEXT,
    phone TEXT,
    telegram TEXT,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS balance_log (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    type TEXT NOT NULL DEFAULT 'manual_adjustment',
    amount INTEGER NOT NULL DEFAULT 0,
    balance_before INTEGER,
    balance_after INTEGER,
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    delta INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS plans (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    included_generations INTEGER NOT NULL,
    price_rub INTEGER NOT NULL,
    overage_price_rub INTEGER NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS generations (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    photo_urls JSONB NOT NULL DEFAULT '[]'::jsonb,
    prompt TEXT NOT NULL DEFAULT '',
    params JSONB NOT NULL DEFAULT '{}'::jsonb,
    status TEXT NOT NULL,
    result_url TEXT,
    thumbnail_url TEXT,
    error_code TEXT,
    error_message TEXT,
    retry_of TEXT REFERENCES generations(id) ON DELETE SET NULL,
    attempts INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ
);

ALTER TABLE accounts ADD COLUMN IF NOT EXISTS company_name TEXT;
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS plan_code TEXT NOT NULL DEFAULT 'trial';
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE clients ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE balance_log ADD COLUMN IF NOT EXISTS type TEXT NOT NULL DEFAULT 'manual_adjustment';
ALTER TABLE balance_log ADD COLUMN IF NOT EXISTS amount INTEGER NOT NULL DEFAULT 0;
ALTER TABLE balance_log ADD COLUMN IF NOT EXISTS balance_before INTEGER;
ALTER TABLE balance_log ADD COLUMN IF NOT EXISTS balance_after INTEGER;
ALTER TABLE balance_log ADD COLUMN IF NOT EXISTS meta JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE generations ADD COLUMN IF NOT EXISTS prompt TEXT NOT NULL DEFAULT '';
ALTER TABLE generations ADD COLUMN IF NOT EXISTS thumbnail_url TEXT;
ALTER TABLE generations ADD COLUMN IF NOT EXISTS error_code TEXT;
ALTER TABLE generations ADD COLUMN IF NOT EXISTS completed_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_accounts_email ON accounts (LOWER(email));
CREATE INDEX IF NOT EXISTS idx_clients_account_id ON clients (account_id);
CREATE INDEX IF NOT EXISTS idx_clients_search ON clients (LOWER(first_name), LOWER(COALESCE(last_name, '')), LOWER(COALESCE(phone, '')), LOWER(COALESCE(telegram, '')));
CREATE INDEX IF NOT EXISTS idx_reset_tokens_account_id ON password_reset_tokens (account_id);
CREATE INDEX IF NOT EXISTS idx_generations_account_client_created ON generations (account_id, client_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_plans_is_active ON plans (is_active);

INSERT INTO plans (code, name, included_generations, price_rub, overage_price_rub, is_active)
VALUES
    ('trial', 'Trial', 5, 0, 0, TRUE),
    ('city_start', 'City Start', 200, 9900, 60, TRUE),
    ('street_pro', 'Street Pro', 400, 17900, 50, TRUE),
    ('track_max', 'Track Max', 1000, 39900, 40, TRUE)
ON CONFLICT (code) DO NOTHING;
