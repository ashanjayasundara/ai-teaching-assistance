-- Application schema: users, chat history and token usage ledger.
-- All objects live in the dedicated "chatbot_app" schema so they stay apart
-- from the business data that SQL chat is allowed to query.

CREATE TABLE chatbot_app.users (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    username            text        NOT NULL,
    email               text        NOT NULL,
    full_name           text        NOT NULL DEFAULT '',
    password_hash       text        NOT NULL,
    is_active           boolean     NOT NULL DEFAULT true,
    is_admin            boolean     NOT NULL DEFAULT false,
    -- NULL = fall back to the server-wide default (0 = unlimited)
    daily_token_limit   integer     CHECK (daily_token_limit   IS NULL OR daily_token_limit   >= 0),
    monthly_token_limit integer     CHECK (monthly_token_limit IS NULL OR monthly_token_limit >= 0),
    created_at          timestamptz NOT NULL DEFAULT now(),
    last_login_at       timestamptz
);

CREATE UNIQUE INDEX users_username_key ON chatbot_app.users (lower(username));
CREATE UNIQUE INDEX users_email_key    ON chatbot_app.users (lower(email));

CREATE TABLE chatbot_app.chat_sessions (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     uuid        NOT NULL REFERENCES chatbot_app.users (id) ON DELETE CASCADE,
    title       text        NOT NULL DEFAULT 'New chat',
    mode        text        NOT NULL CHECK (mode IN ('rag', 'sql')),
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX chat_sessions_user_recent_idx
    ON chatbot_app.chat_sessions (user_id, updated_at DESC);

CREATE TABLE chatbot_app.chat_messages (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id         uuid        NOT NULL REFERENCES chatbot_app.chat_sessions (id) ON DELETE CASCADE,
    role               text        NOT NULL CHECK (role IN ('user', 'assistant')),
    content            text        NOT NULL,
    sources            jsonb       NOT NULL DEFAULT '[]'::jsonb,
    prompt_tokens      integer     NOT NULL DEFAULT 0,
    completion_tokens  integer     NOT NULL DEFAULT 0,
    total_tokens       integer     NOT NULL DEFAULT 0,
    created_at         timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX chat_messages_session_idx
    ON chatbot_app.chat_messages (session_id, created_at);

-- Append-only ledger: one row per answered question. Daily, monthly and
-- per-session figures are aggregated from it. Rows survive session deletion
-- (session_id becomes NULL) so usage totals and quotas stay accurate.
CREATE TABLE chatbot_app.token_usage (
    id                 bigserial PRIMARY KEY,
    user_id            uuid        NOT NULL REFERENCES chatbot_app.users (id) ON DELETE CASCADE,
    session_id         uuid        REFERENCES chatbot_app.chat_sessions (id) ON DELETE SET NULL,
    message_id         uuid        REFERENCES chatbot_app.chat_messages (id) ON DELETE SET NULL,
    model              text        NOT NULL DEFAULT '',
    prompt_tokens      integer     NOT NULL DEFAULT 0,
    completion_tokens  integer     NOT NULL DEFAULT 0,
    total_tokens       integer     NOT NULL DEFAULT 0,
    estimated          boolean     NOT NULL DEFAULT false,
    usage_date         date        NOT NULL DEFAULT ((now() AT TIME ZONE 'utc')::date),
    created_at         timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX token_usage_user_date_idx    ON chatbot_app.token_usage (user_id, usage_date);
CREATE INDEX token_usage_session_idx      ON chatbot_app.token_usage (session_id);
