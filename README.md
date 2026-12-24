## Pipeline CLI

A PowerShell CLI is provided to simplify pipeline execution, testing, database exploration, and dbt documentation.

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
| Pipeline | `cron` | Display the cron schedule |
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
```

### Interactive dbt Documentation

```powershell
.\pipeline.ps1 dbt-docs
.\pipeline.ps1 dbt-serve
```

Open http://localhost:8080 to explore models, dependencies, column metadata, data tests, and lineage.

The CLI is an optional convenience layer. All underlying Docker Compose commands remain available and do not require PowerShell.



## Bonus: Docker Hub Deployment

The pipeline image is published to Docker Hub using an automated GitHub Actions CI/CD workflow.

**Docker Hub Registry:** [yessinedev/datagram-data-engineering](https://hub.docker.com/r/yessinedev/datagram-data-engineering)

**Release:** `v1.0.0`

### Pull the Docker Image

```bash
docker pull yessinedev/datagram-data-engineering:v1.0.0
```

### Validate the Published Image

```bash
docker run --rm yessinedev/datagram-data-engineering:v1.0.0 python -m pytest -q
```

Validation result:

```text
17 passed, 18 warnings in 0.79s
```

### CI/CD Workflow

The GitHub Actions workflow performs the following operations:

- Validates the Docker Compose configuration.
- Builds the pipeline Docker image.
- Executes Python unit tests.
- Starts an isolated PostgreSQL instance.
- Validates dbt configuration and database connectivity.
- Publishes the tested image to Docker Hub when a versioned Git tag is pushed.

Database credentials are generated dynamically during CI execution. Docker Hub authentication is managed through GitHub Actions secrets.

Docker images are published using semantic version tags, ensuring reproducible and identifiable releases.

A normal push to `main` runs CI validation without publishing an image. A version tag such as `v1.0.0` triggers the release workflow.
