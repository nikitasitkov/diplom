CREATE TABLE IF NOT EXISTS bot_users (
    vk_user_id BIGINT PRIMARY KEY,
    first_name TEXT,
    last_name TEXT,
    sex SMALLINT,
    bdate TEXT,
    age SMALLINT,
    city_id INTEGER,
    city_title TEXT,
    target_sex SMALLINT,
    age_from SMALLINT,
    age_to SMALLINT,
    search_offset INTEGER NOT NULL DEFAULT 0,
    current_candidate_vk_id BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS vk_profiles (
    vk_user_id BIGINT PRIMARY KEY,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    screen_name TEXT,
    profile_url TEXT NOT NULL,
    is_closed BOOLEAN,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'candidate_status') THEN
        CREATE TYPE candidate_status AS ENUM ('shown', 'favorite', 'blacklisted');
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS bot_user_candidates (
    id BIGSERIAL PRIMARY KEY,
    bot_user_id BIGINT NOT NULL REFERENCES bot_users(vk_user_id) ON DELETE CASCADE,
    candidate_id BIGINT NOT NULL REFERENCES vk_profiles(vk_user_id) ON DELETE CASCADE,
    status candidate_status NOT NULL DEFAULT 'shown',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (bot_user_id, candidate_id)
);

CREATE INDEX IF NOT EXISTS idx_bot_user_candidates_user_status
    ON bot_user_candidates (bot_user_id, status);

CREATE INDEX IF NOT EXISTS idx_bot_users_current_candidate
    ON bot_users (current_candidate_vk_id);
