CREATE TABLE IF NOT EXISTS preview (
    id TEXT PRIMARY KEY,
    access_hash TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    spec TEXT NOT NULL,
    created INTEGER NOT NULL,
    state TEXT NOT NULL DEFAULT 'queued',
    sample TEXT,
    UNIQUE (access_hash, request_hash)
);
