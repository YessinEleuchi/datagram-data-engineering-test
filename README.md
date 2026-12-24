# Tunisianet Data Engineering Pipeline

The pipeline crawls a Tunisianet category, validates the products, loads them
into PostgreSQL, transforms them with dbt, and runs on a cron schedule in Docker.

```text
cron -> crawl -> checks -> ingest -> dbt build
          |                  |          |
     JSON + rejects    scraping.*   analytics.*
```

| Document | Content |
|---|---|
| [DECISIONS.md](DECISIONS.md) | Technical choices, rejected alternatives and reasons |
| [DATA_QUALITY.md](DATA_QUALITY.md) | Data-quality issues, with examples and evidence |
| [AI_USAGE.md](AI_USAGE.md) | AI tools used and cases where the AI was wrong |

## 1. Run instructions

### Prerequisites

- Docker with Docker Compose v2
- Git
- Internet access to Tunisianet
- PowerShell, only for the optional `pipeline.ps1` commands

### Start the project

1. Clone the repository:

```bash
git clone https://github.com/YessinEleuchi/datagram-data-engineering-test.git
cd datagram-data-engineering-test
```

2. Create the configuration file:

```bash
cp .env.example .env
```

3. Open `.env` and set `POSTGRES_PASSWORD`. **This is mandatory:** the value is
   empty in `.env.example`, and Docker Compose refuses to start without it.
   Use letters and digits only, because the value is also written to the cron file.

4. If port 5432 is already used on the machine, change `POSTGRES_PORT`.

5. Build and start the services:

```bash
docker compose up -d --build
```

6. Check that `datagram-postgres` is `healthy` and `datagram-pipeline` is running:

```bash
docker compose ps
docker compose logs pipeline
```

Expected output of the pipeline container:

```text
PostgreSQL schema ready.
Pipeline scheduled: 0 */2 * * *
```

The database schema is created automatically. The first scheduled run starts at
the next even hour, in UTC.

### Run the pipeline without waiting for cron

```bash
docker compose exec pipeline python -m orchestration.run_pipeline
```

The last line must be `Pipeline succeeded: <run_id>`.

### Read the results

```bash
docker compose exec postgres psql -U datagram -d datagram -c "select status, started_at, finished_at, records_loaded, error_message from scraping.scrape_runs order by started_at"
docker compose exec postgres psql -U datagram -d datagram -c "select * from analytics.analytics order by average_price desc"
docker compose exec postgres psql -U datagram -d datagram -c "select * from analytics.price_movements order by largest_drop desc limit 10"
```

If `POSTGRES_USER`, `POSTGRES_DB` or `DBT_SCHEMA` was changed in `.env`, use the
same values in these commands.

### Load an existing JSON file

```bash
docker compose exec pipeline python -m ingestion.ingest data/runs/<run_id>/products.json
docker compose exec pipeline dbt build --project-dir dbt --profiles-dir dbt
```

Loading the same file a second time prints `File already loaded` and inserts nothing.
This command loads the file only; dbt must be run afterwards, as shown.

### Crawl another category

Set `CATEGORY_URL` in `.env`, then run `docker compose up -d` again.

### Stop the project

```bash
docker compose stop
```

`docker compose down` removes the containers and keeps the data.
`docker compose down -v` also deletes the database.

## 2. Configuration

All settings are environment variables, read from `.env`.

| Variable | Default | Role |
|---|---|---|
| `POSTGRES_PASSWORD` | none, **required** | Database password |
| `POSTGRES_USER` | `datagram` | Database user |
| `POSTGRES_DB` | `datagram` | Database name |
| `POSTGRES_PORT` | `5432` | Port on the host, bound to `127.0.0.1` |
| `DBT_SCHEMA` | `analytics` | Schema of the dbt models |
| `CRON_SCHEDULE` | `0 */2 * * *` | Schedule of the pipeline, in UTC |
| `CATEGORY_URL` | category `701-ordinateur-de-bureau` | Category to crawl |
| `CRAWLER_CONCURRENCY` | `5` | Pages fetched at the same time |
| `REQUESTS_PER_SECOND` | `2` | Rate limit |
| `REQUEST_TIMEOUT_SECONDS` | `20` | Timeout of one request |
| `MAX_RETRIES` | `4` | Total attempts per page |
| `MAX_REJECTION_RATE` | `0.10` | Maximum share of rejected records |

PostgreSQL applies the user, password and database name only when its volume is
created. Changing them later in `.env` does not change an existing database.

## 3. How it works

| Step | What it does | Result |
|---|---|---|
| Crawl | Finds the number of pages, fetches them concurrently, retries timeouts, 5xx and 429 with backoff, validates each record | `data/runs/<run_id>/products.json` and `data/rejects/<run_id>/rejects.json` |
| Checks | Runs the 7 checks below | The run continues, or is marked `failed` |
| Ingest | Inserts all rows and the file hash in one transaction | `scraping.raw_data`, `scraping.scrape_runs` |
| dbt build | Builds the seed, models and snapshot, and runs the data tests | `analytics.*` |

If a step fails, the next ones do not run. The run is marked `failed` and the step
name is saved in `scrape_runs.error_message`.

### Checks before loading

| Check | Rule |
|---|---|
| `non_empty` | At least one product |
| `valid_prices` | No missing, zero or negative price |
| `unique_product_ids` | No duplicated product |
| `unique_ranks` | No duplicated rank; gaps are accepted |
| `failed_pages` | At most 10% of the pages, with one failed page always accepted |
| `product_count_change` | At most 30% difference with the previous loaded run of the same category |
| `rejection_rate` | At most `MAX_REJECTION_RATE` |

### Database tables

| Table | Content |
|---|---|
| `scraping.scrape_runs` | One row per run: status, timing, counts, files and error |
| `scraping.raw_data` | Records as received from the site, one row per product per run |
| `analytics_reference.brand_mapping` | dbt seed with the canonical brand names |
| `analytics.stg_raw_data` | View that cleans names and brands |
| `analytics.product` | Current state of each product |
| `analytics_snapshots.product_snapshot` | History of name, brand and URLs (SCD Type 2) |
| `analytics.ranking` | Rank and maximum rank, one row per product per run |
| `analytics.price` | Price, old price, discount and price change, one row per product per run |
| `analytics.analytics` | Average price and median rank per brand, latest run only |
| `analytics.price_movements` | First price, latest price, largest drop and number of changes per product |

`discount` is an amount in DT, not a percentage. `price_change` is null on the
first observation of a product.

## 4. Data-quality issues

| ID | Issue | Example | Handling |
|---|---|---|---|
| DQ-01 | Same name for different products (33 names, 70 products) | IDs `94384` (489 DT) and `93635` (549 DT) | The product ID is the key; products are never merged by name |
| DQ-02 | Draft prefix `copie de` in the name | IDs `102263` and `102143` | Prefix removed in `stg_raw_data` |
| DQ-03 | URL and image of another product | ID `90835`: Apple screen with an MSI URL | Documented and kept as is; the URL is never used to identify a product |
| DQ-04 | Repeated or non-breaking spaces, `''` used for inches | IDs `83040`, `97187`, `101234` | Normalized in `stg_raw_data` |
| DQ-05 | Inconsistent case of brand names | `Asus`, `Bmax`, `GIGABYTE` | Cleaned with the `brand_mapping` seed |

Details and screenshots are in [DATA_QUALITY.md](DATA_QUALITY.md).

## 5. Findings

The figures come from the submitted database, `submission/datagram.dump`.

### Collection

| Metric | Result |
|---|---:|
| Successful scheduled runs | 7 |
| First and last scheduled runs (UTC) | 2026-12-23 20:00 and 2026-12-24 08:00 |
| Time between them | 12 hours |
| Successful manual runs | 1 |
| Failed runs in the database | 1 |
| Pages per run | 27 |
| Products per run | 645 |
| Rejected records | 0 |
| Rows in `raw_data`, `price` and `ranking` | 5,805 each (9 runs x 645 products) |

`raw_data` contains 9 runs because the failed run stopped at `dbt build`, after
its data had passed the checks and been loaded.

`submission/pipeline.log` shows 10 runs. The first one, started at 19:29:44 on
December 23, also failed at `dbt build` and is not in the submitted database.
Both failures happened during manual runs, before the first scheduled run. The
log contains the dbt exit code but not the dbt error message.

### Prices

| Metric | Result |
|---|---:|
| Products whose price changed | 0 of 645 |
| Largest price drop | 0.00 DT |
| Average price | 3,303.04 DT |
| Median price | 2,699.00 DT |
| Lowest and highest price | 159.00 DT and 29,899.00 DT |
| Products whose rank changed | 0 of 645 |
| Products whose name, brand or URL changed | 0 of 645 |

No price moved during these 12 hours. The submitted data therefore does not
exercise `price_change` with real values.

### Discounts

15 products of 645 (2.3%) are discounted, by 330.67 DT on average.

| Discount | Product | Price | Old price |
|---|---|---:|---:|
| Largest amount: 600 DT | `99027`, LG 34" WQHD screen | 1,999 DT | 2,599 DT |
| Largest percentage: 24.0% | `95387`, LG UltraGear 27" screen | 759 DT | 999 DT |

LG has 7 of the 15 discounted products.

### Brands

The category contains 27 brands. The four largest are Tunisianet (131 products),
MSI (127), ASUS (81) and Dell (77), which is 64.5% of the products.

### Result of the `analytics` model

Latest run only, products without a discount, in the first half of the ranking,
and brands with an average price above 300 DT.

| Brand | Average price (DT) | Median rank |
|---|---:|---:|
| StarBoard | 2,359.00 | 271 |
| Lenovo | 2,079.25 | 254.5 |
| Dell | 1,658.67 | 242 |
| HP | 1,540.57 | 205 |
| CHUWI | 1,519.00 | 188 |
| Tunisianet | 1,462.12 | 174.5 |
| ASUS | 1,386.63 | 153.5 |
| MSI | 1,276.64 | 159 |
| Blackview | 1,125.57 | 166 |
| BMAX | 922.00 | 130 |
| ASRock | 829.00 | 124.5 |
| Aiwa | 669.00 | 108 |
| LG | 667.71 | 55 |
| Redragon | 573.44 | 61 |
| Iiyama | 545.91 | 63 |
| SUIRGE | 469.00 | 3 |
| Gigabyte | 442.75 | 58 |
| AERO | 421.00 | 65 |
| Samsung | 364.00 | 42.5 |
| Cooler Master | 349.00 | 37 |

StarBoard, Aiwa and Cooler Master each have a single product in this selection.

## 6. Tests

```bash
docker compose exec pipeline python -m pytest -q
docker compose exec pipeline dbt build --project-dir dbt --profiles-dir dbt
```

| Test | Result | Scope |
|---|---|---|
| Python tests | 17 passed | Parsing, retries, failed pages, ranks, rejects, quality checks |
| dbt data tests | 37 passed | Primary keys, foreign keys, required columns, 2 custom tests |
| Full `dbt build` | 45 successful steps | 1 seed, 6 models, 1 snapshot, 37 tests |

The custom tests are `assert_price_change_matches_previous_run`, which recalculates
`price_change` from `raw_data`, and `assert_positive_prices`.

## 7. Known limits

- **Late runs and product history:** `price`, `ranking`, `product` and
  `price_movements` stay correct when an older run is loaded after a newer one.
  `product_snapshot` does not receive the old attribute values of that run.
- **Reformatted files:** duplicate detection uses the exact bytes of the file. The
  same data saved with another JSON format is loaded as a new run.
- **Interrupted runs:** if the container stops during a run, the run keeps the
  status `running`. Nothing prevents two runs from overlapping.
- **dbt errors:** `scrape_runs.error_message` contains the exit code of dbt. For
  scheduled runs, the full message is in `logs/cron.log`.
- **Test coverage:** ingestion and late runs have no automated Python test, and CI
  checks the dbt connection without running `dbt build`.

## 8. Optional PowerShell commands

`pipeline.ps1` wraps the Docker Compose commands. `.env` must exist first.

| Command | Role |
|---|---|
| `setup`, `up`, `stop`, `status` | Build and start, start, stop, show the containers |
| `run`, `test`, `logs` | Run the pipeline, run the Python tests, follow the log |
| `cron` | Show the cron file. **It displays the database password.** |
| `db`, `tables` | Open `psql`, list the tables |
| `runs`, `raw`, `products`, `prices`, `ranking`, `analytics`, `movements` | Show the content of a table, with an optional `-Limit` |
| `dbt-debug`, `dbt-build`, `dbt-test` | Check the connection, build everything, run the data tests |
| `dbt-docs`, `dbt-serve` | Generate the dbt documentation, serve it on <http://localhost:8080> |

```powershell
.\pipeline.ps1 setup
.\pipeline.ps1 run
.\pipeline.ps1 runs -Limit 10
```

## 9. Bonus: Docker Hub

Image: [yessinedev/datagram-data-engineering](https://hub.docker.com/r/yessinedev/datagram-data-engineering)

| Version | Content |
|---|---|
| `v1.0.0` | First published image |
| `v1.0.1` | Automatic schema creation, default crawler settings, BeautifulSoup update |

```bash
docker pull yessinedev/datagram-data-engineering:v1.0.1
docker run --rm yessinedev/datagram-data-engineering:v1.0.1 python -m pytest -q
```

To run the image without this repository, PostgreSQL must be provided separately,
and these variables are required: `DATABASE_HOST`, `DATABASE_PORT`,
`DATABASE_NAME`, `DATABASE_USER`, `DATABASE_PASSWORD`, `DBT_SCHEMA`,
`CATEGORY_URL` and `CRON_SCHEDULE`.

GitHub Actions validates the Compose file, builds the image, runs the Python
tests, starts PostgreSQL and checks the dbt connection. A `vX.Y.Z` tag also
publishes the image to Docker Hub.

## 10. Submission files

| File | Content |
|---|---|
| `submission/datagram.dump` | PostgreSQL dump: `scraping`, `analytics`, `analytics_reference`, `analytics_snapshots` |
| `submission/schema.sql` | Structure of the database |
| `submission/cron.log` | Full output of the 7 scheduled runs |
| `submission/pipeline.log` | Steps of all runs, manual and scheduled |
| `submission/runs.txt` | Content of `scrape_runs` |

Restore the dump in a separate database:

```bash
docker compose cp submission/datagram.dump postgres:/tmp/datagram.dump
docker compose exec postgres createdb -U datagram datagram_restore
docker compose exec postgres pg_restore -U datagram -d datagram_restore --no-owner /tmp/datagram.dump
```
