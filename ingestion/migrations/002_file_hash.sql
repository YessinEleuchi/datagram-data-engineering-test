ALTER TABLE scraping.scrape_runs
ADD COLUMN IF NOT EXISTS file_hash VARCHAR(64);


CREATE UNIQUE INDEX IF NOT EXISTS
uq_scrape_runs_success_file_hash
ON scraping.scrape_runs(file_hash)
WHERE
    file_hash IS NOT NULL
    AND status = 'success';