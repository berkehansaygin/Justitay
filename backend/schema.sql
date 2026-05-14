DROP TABLE IF EXISTS cases;

CREATE TABLE cases (
    id SERIAL PRIMARY KEY,
    title TEXT,
    content TEXT NOT NULL,
    raw_text TEXT,
    metadata JSONB DEFAULT '{}'::jsonb,
    embedding JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_cases_metadata
ON cases USING GIN (metadata);