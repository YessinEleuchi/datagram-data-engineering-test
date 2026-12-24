
## Pipeline CLI

A PowerShell CLI is provided to simplify pipeline execution,
testing, database exploration, and dbt documentation.

Docker Compose remains the underlying execution mechanism.

### Quick Start

```powershell
.\pipeline.ps1 setup
.\pipeline.ps1 run
.\pipeline.ps1 status
```

### Available Commands

| Category | Command | Description |
|---|---|---|
| Infrastructure | `setup` | Build and start services |
| Infrastructure | `up` | Start services |
| Infrastructure | `stop` | Stop services without removing data |
| Infrastructure | `status` | Display container status |
| Pipeline | `run` | Execute the complete pipeline |
| Pipeline | `test` | Run Python tests |
| Pipeline | `cron` | Display cron configuration |
| Pipeline | `logs` | Follow pipeline execution logs |
| Database | `db` | Open the PostgreSQL shell |
| Database | `tables` | List database tables |
| Database | `runs` | Display recent scrape runs |
| Database | `raw` | Explore raw data |
| Database | `products` | Explore products |
| Database | `prices` | Explore price history |
| Database | `ranking` | Explore product rankings |
| Database | `analytics` | Display brand analytics |
| Database | `movements` | Explore price movements |
| dbt | `dbt-debug` | Validate dbt configuration and connectivity |
| dbt | `dbt-build` | Build models and execute data tests |
| dbt | `dbt-test` | Execute dbt data tests |
| dbt | `dbt-docs` | Generate documentation artifacts |
| dbt | `dbt-serve` | Serve interactive dbt documentation |

### Data Exploration

```powershell
.\pipeline.ps1 runs -Limit 10
.\pipeline.ps1 products -Limit 50
.\pipeline.ps1 analytics
.\pipeline.ps1 movements
```

### Interactive dbt Documentation

```powershell
.\pipeline.ps1 dbt-docs
.\pipeline.ps1 dbt-serve
```

Open [http://localhost:8080](http://localhost:8080) to explore
model dependencies, column metadata, data tests, and lineage.

The CLI is an optional convenience layer. All underlying
Docker Compose commands remain available without PowerShell.


## Data Findings

The collected dataset covers approximately 12 hours of
scheduled observations, from December 23 to December 24, 2026.

The pipeline was scheduled every two hours.

### Collection Results

| Metric | Result |
|---|---:|
| Total recorded runs | 9 |
| Successful runs | 8 |
| Failed runs | 1 |
| Successful scheduled runs | 7 |
| Scheduled execution success rate | 100% |
| Overall execution success rate | 88.9% |
| Unique products | 645 |
| Raw observations | 5,805 |
| Historical price observations | 5,805 |
| Historical ranking observations | 5,805 |
| Rejected records | 0 |

Seven consecutive scheduled executions completed successfully
over approximately 12 hours.

The collected product count remained stable at 645 products
per execution.

### Database Volumes

| Schema | Table | Rows |
|---|---|---:|
| `scraping` | `scrape_runs` | 9 |
| `scraping` | `raw_data` | 5,805 |
| `analytics` | `product` | 645 |
| `analytics` | `price` | 5,805 |
| `analytics` | `ranking` | 5,805 |
| `analytics` | `price_movements` | 645 |

The relationship between raw and historical observations
is consistent with the recorded executions:

```text
9 runs × 645 products = 5,805 observations
```

### Price Movements

| Metric | Result |
|---|---:|
| Products analyzed | 645 |
| Products with price changes | 0 |
| Total price changes | 0 |
| Largest observed price drop | 0.00 TND |

No price changes were observed during the collection period.

Despite stable prices, the pipeline retained historical
observations across executions, allowing future price
variations to be analyzed without losing previous data.

### Failure Handling

One historical execution failed after completing data ingestion.

Its loaded observations were preserved, while the overall
pipeline status remained failed.

Subsequent executions completed successfully.

This distinguishes successful data loading from successful
completion of the complete pipeline.


## Testing and Validation

The project includes automated Python tests and dbt data tests.

| Validation | Result |
|---|---|
| Python tests | 17 passed |
| Python test warnings on v1.0.1 | 0 |
| dbt data tests | 37 passed |
| dbt build | 45 successful operations |
| GitHub Actions | Passed |
| Docker Hub image pull | Verified |
| Automatic database initialization | Verified on a fresh database |

Run the Python tests:

```powershell
.\pipeline.ps1 test
```

Run the dbt tests:

```powershell
.\pipeline.ps1 dbt-test
```

Build models and execute data tests:

```powershell
.\pipeline.ps1 dbt-build
```


## Bonus: Docker Hub Deployment

The pipeline image is published to Docker Hub through
an automated GitHub Actions CI/CD workflow.

**Registry:** [yessinedev/datagram-data-engineering](https://hub.docker.com/r/yessinedev/datagram-data-engineering)

**Latest release:** `v1.0.1`

### Release History

| Version | Description |
|---|---|
| `v1.0.0` | Initial distributed pipeline image |
| `v1.0.1` | Automatic database initialization, runtime crawler defaults, and BeautifulSoup dependency update |

### Pull the Docker Image

```bash
docker pull yessinedev/datagram-data-engineering:v1.0.1
```

### Validate the Published Image

```bash
docker run --rm yessinedev/datagram-data-engineering:v1.0.1 python -m pytest -q
```

Verified output:

```text
................. [100%]
17 passed in 0.68s
```

### Automatic Database Initialization

Starting from `v1.0.1`, the pipeline automatically initializes
its PostgreSQL schema during container startup.

The startup process:

1. Applies default crawler settings.
2. Validates database connection parameters.
3. Waits for PostgreSQL using bounded connection retries.
4. Applies the additive SQL schema within a transaction.
5. Configures and starts cron.

No manual execution of `schema.sql` is required for a
fresh PostgreSQL database when the container starts
with its default command.

The initialization process does not delete existing data.

A standalone startup test was performed using the published
image, a separate Docker network, and a fresh PostgreSQL volume.

Verified startup output:

```text
PostgreSQL schema ready.
Pipeline scheduled: 0 2 * * *
```

PostgreSQL remains a separate service. Database credentials
must be supplied at runtime.

Overriding the default container command bypasses the startup
initialization process, allowing unit tests to execute without
a database connection.

### Default Crawler Configuration

| Variable | Default value |
|---|---:|
| `CRAWLER_CONCURRENCY` | 5 |
| `REQUESTS_PER_SECOND` | 2 |
| `REQUEST_TIMEOUT_SECONDS` | 20 |
| `MAX_RETRIES` | 4 |
| `MAX_REJECTION_RATE` | 0.10 |

These values can be overridden through runtime environment
variables without rebuilding the image.

### CI/CD Workflow

The GitHub Actions workflow performs the following operations:

- Validates the Docker Compose configuration.
- Builds the pipeline Docker image.
- Executes Python unit tests.
- Starts an isolated PostgreSQL instance.
- Validates dbt configuration and database connectivity.
- Publishes the tested image when a versioned Git tag is pushed.

Temporary database credentials are generated during
CI execution and masked in workflow logs.

Docker Hub authentication is managed through GitHub Actions
repository variables and secrets.

A normal push to `main` or a pull request triggers CI
validation without publishing an image.

A versioned Git tag, such as `v1.0.1`, triggers the
release publication workflow.


## Submission Artifacts

The `submission/` directory contains the collected data
and execution evidence.

| File | Description |
|---|---|
| `submission/datagram.dump` | Complete PostgreSQL backup |
| `submission/schema.sql` | Exported database structure |
| `submission/cron.log` | Scheduled execution logs |
| `submission/pipeline.log` | Pipeline execution logs |
| `submission/runs.txt` | Recorded execution history |

The PostgreSQL dump contains the collected observations,
execution metadata, and transformed dbt models.

The original execution history, including failed runs,
has been preserved for traceability.


## Additional Documentation

- [DECISIONS.md](./DECISIONS.md): Technical decisions,
  rejected alternatives, and their justification.
- [AI_USAGE.md](./AI_USAGE.md): AI-assisted development
  and examples of corrected suggestions.
- [DATA_QUALITY.md](./DATA_QUALITY.md): Observed source
  data quality issues and normalization approaches.
