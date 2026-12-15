CREATE TABLE users (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL UNIQUE CHECK (email = lower(btrim(email)) AND email <> ''),
    password_hash text NOT NULL CHECK (password_hash <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE images (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users(id),
    path text NOT NULL CHECK (path <> ''),
    original_name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, id)
);

CREATE TABLE jobs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users(id),
    image_id bigint NOT NULL,
    FOREIGN KEY (user_id, image_id) REFERENCES images(user_id, id),
    filter text NOT NULL CHECK (filter IN ('grayscale','blur','sharpen','sobel')),
    threads integer NOT NULL CHECK (threads > 0),
    tile_size integer NOT NULL CHECK (tile_size > 0),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','completed','failed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    finished_at timestamptz,
    output_path text,
    processing_ms double precision CHECK (processing_ms >= 0 AND processing_ms < 'Infinity'),
    tiles_total bigint NOT NULL DEFAULT 0 CHECK (tiles_total >= 0),
    tiles_completed bigint NOT NULL DEFAULT 0 CHECK (tiles_completed BETWEEN 0 AND tiles_total),
    error text,
    CHECK ((status IN ('completed','failed')) = (finished_at IS NOT NULL)),
    CHECK (status NOT IN ('running','completed') OR started_at IS NOT NULL),
    CHECK ((status = 'completed') = (output_path IS NOT NULL)),
    CHECK (status <> 'completed' OR (output_path <> '' AND processing_ms IS NOT NULL
        AND tiles_total > 0 AND tiles_total = tiles_completed)),
    CHECK ((status = 'failed') = (error IS NOT NULL))
);
CREATE INDEX jobs_history ON jobs (user_id, created_at DESC, id DESC);
