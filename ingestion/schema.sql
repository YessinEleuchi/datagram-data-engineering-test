CREATE SCHEMA IF NOT EXISTS scraping;


CREATE TABLE IF NOT EXISTS scraping.scrape_runs (
    run_id UUID PRIMARY KEY,

    source_url TEXT NOT NULL,

    status VARCHAR(20) NOT NULL
        CHECK (status IN ('running', 'success', 'failed')),

    started_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    finished_at TIMESTAMP,

    records_extracted INTEGER NOT NULL DEFAULT 0,

    records_valid INTEGER NOT NULL DEFAULT 0,

    records_rejected INTEGER NOT NULL DEFAULT 0,

    records_loaded INTEGER NOT NULL DEFAULT 0,

    output_file TEXT,

    reject_file TEXT,

    file_hash VARCHAR(64),

    error_message TEXT
);


-- Support databases created before the file_hash
-- column was introduced.

ALTER TABLE scraping.scrape_runs
ADD COLUMN IF NOT EXISTS file_hash VARCHAR(64);


-- A file can be loaded only once,
-- whatever happens to its run afterwards.

CREATE UNIQUE INDEX IF NOT EXISTS uq_scrape_runs_loaded_file_hash
ON scraping.scrape_runs (file_hash)
WHERE records_loaded > 0;


CREATE TABLE IF NOT EXISTS scraping.raw_data (
    id BIGSERIAL PRIMARY KEY,

    run_id UUID NOT NULL,

    product_id BIGINT NOT NULL,

    name TEXT NOT NULL,

    price NUMERIC(12,2) NOT NULL,

    price_old NUMERIC(12,2),

    brand TEXT NOT NULL,

    rank INTEGER NOT NULL,

    image_url TEXT NOT NULL,

    product_url TEXT NOT NULL,

    created TIMESTAMP NOT NULL,

    loaded_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_raw_data_run
        FOREIGN KEY (run_id)
        REFERENCES scraping.scrape_runs(run_id),

    CONSTRAINT uq_raw_data_run_product
        UNIQUE (run_id, product_id)
);
