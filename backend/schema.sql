CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS videos (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    duration double precision NOT NULL CHECK (duration > 0),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','processing','ready','failed')),
    progress integer NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
    error text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS frames (
    video_id uuid REFERENCES videos ON DELETE CASCADE,
    timestamp_ms integer CHECK (timestamp_ms >= 0),
    embedding vector(512) NOT NULL,
    PRIMARY KEY (video_id, timestamp_ms)
);
