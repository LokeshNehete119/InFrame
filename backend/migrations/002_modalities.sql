CREATE TABLE modality_jobs (
    video_id uuid REFERENCES videos ON DELETE CASCADE,
    mode text CHECK (mode IN ('speech','sound','ocr')),
    state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','processing','ready','failed','no_audio')),
    progress integer NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
    cursor_ms integer NOT NULL DEFAULT -1,
    error text,
    PRIMARY KEY (video_id, mode)
);
CREATE TABLE speech_segments (
    video_id uuid REFERENCES videos ON DELETE CASCADE,
    timestamp_ms integer NOT NULL,
    end_ms integer NOT NULL,
    evidence text NOT NULL,
    embedding vector(384),
    PRIMARY KEY(video_id, timestamp_ms)
);
CREATE TABLE sound_windows (
    video_id uuid REFERENCES videos ON DELETE CASCADE,
    timestamp_ms integer NOT NULL,
    end_ms integer NOT NULL,
    embedding vector(512) NOT NULL,
    PRIMARY KEY(video_id, timestamp_ms)
);
CREATE TABLE ocr_frames (
    video_id uuid REFERENCES videos ON DELETE CASCADE,
    timestamp_ms integer NOT NULL,
    evidence text NOT NULL,
    PRIMARY KEY(video_id, timestamp_ms)
);

CREATE FUNCTION queue_modalities() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO modality_jobs(video_id, mode) VALUES (NEW.id,'speech'),(NEW.id,'sound'),(NEW.id,'ocr');
    RETURN NEW;
END;
$$;
CREATE TRIGGER queue_modalities AFTER INSERT ON videos
FOR EACH ROW EXECUTE FUNCTION queue_modalities();
INSERT INTO modality_jobs(video_id, mode)
SELECT id, mode FROM videos CROSS JOIN unnest(ARRAY['speech','sound','ocr']) AS mode;
