
param(
    [Parameter(Position = 0)]
        [ValidateSet(
            "help", "setup", "up", "stop", "status",
            "run", "test", "cron", "logs",
            "db", "tables", "runs", "raw",
            "products", "prices", "ranking",
            "analytics", "movements",
            "dbt-debug", "dbt-build", "dbt-test",
            "dbt-docs", "dbt-serve"
        )]
        [string]$Command = "help",

    [ValidateRange(1, 500)]
    [int]$Limit = 20,

    [string]$DbUser = "datagram",

    [string]$DbName = "datagram",

    [ValidatePattern("^[A-Za-z_][A-Za-z0-9_]*$")]
    [string]$DbSchema = "analytics"
)

$ErrorActionPreference = "Stop"

function Write-Header {
    param([string]$Title)

    Write-Host ""
    Write-Host "========================================" -ForegroundColor DarkGray
    Write-Host " DATAGRAM | $Title" -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor DarkGray
    Write-Host ""
}

function Invoke-Compose {
    & docker compose @args

    if ($LASTEXITCODE -ne 0) {
        throw "Docker Compose failed (exit code $LASTEXITCODE)."
    }
}

function Invoke-Query {
    param([string]$Sql)

    Invoke-Compose exec -T postgres psql `
        -U $DbUser `
        -d $DbName `
        -v ON_ERROR_STOP=1 `
        -P pager=off `
        -c $Sql
}

function Invoke-Dbt {
    param([string[]]$Actions)

    Invoke-Compose exec -T pipeline `
        dbt @Actions `
        --project-dir /app/dbt `
        --profiles-dir /app/dbt
}

Push-Location $PSScriptRoot

try {
    switch ($Command) {

        "help" {
            Write-Header "Available commands"

            Write-Host @"
INFRASTRUCTURE
  setup       Build and start services
  up          Start services
  stop        Stop services
  status      Show service status

PIPELINE
  run         Run the full pipeline
  test        Run Python tests
  cron        Show cron schedule
  logs        Follow pipeline logs

DATABASE
  db          Open PostgreSQL shell
  tables      List database tables
  runs        Show recent scrape runs
  raw         Show raw data
  products    Show products
  prices      Show price history
  ranking     Show product rankings
  analytics   Show brand analytics
  movements   Show price movements

DBT
  dbt-debug   Check dbt connection
  dbt-build   Build models and run tests
  dbt-test    Run dbt tests only
  dbt-docs    Generate documentation

EXAMPLES
  .\pipeline.ps1 setup
  .\pipeline.ps1 run
  .\pipeline.ps1 runs -Limit 10
  .\pipeline.ps1 products -Limit 50
"@
        }

        "setup" {
            Write-Header "Building project"

            Invoke-Compose up -d --build
        }

        "up" {
            Write-Header "Starting services"

            Invoke-Compose up -d
        }

        "stop" {
            Write-Header "Stopping services"

            Invoke-Compose stop
        }

        "status" {
            Write-Header "Service status"

            Invoke-Compose ps
        }

        "run" {
            Write-Header "Executing pipeline"

            Invoke-Compose exec -T pipeline `
                python -m orchestration.run_pipeline
        }

        "test" {
            Write-Header "Python tests"

            Invoke-Compose exec -T pipeline `
                python -m pytest -v
        }

        "cron" {
            Write-Header "Cron configuration"

            Invoke-Compose exec -T pipeline `
                cat /etc/cron.d/datagram-cron

            Invoke-Compose exec -T pipeline date
        }

        "logs" {
            Write-Header "Pipeline logs"

            Get-Content logs/pipeline.log -Tail 30 -Wait
        }

        "db" {
            Write-Header "PostgreSQL shell"

            Invoke-Compose exec postgres psql `
                -U $DbUser `
                -d $DbName
        }

        "tables" {
            Write-Header "Database tables"

            Invoke-Query @"
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema IN ('scraping', '$DbSchema')
ORDER BY table_schema, table_name;
"@
        }

        "runs" {
            Write-Header "Recent scrape runs"

            Invoke-Query @"
SELECT
    run_id,
    status,
    started_at,
    records_extracted,
    records_loaded,
    records_rejected,
    ROUND(
        EXTRACT(EPOCH FROM (finished_at - started_at)),
        2
    ) AS duration_seconds
FROM scraping.scrape_runs
ORDER BY started_at DESC
LIMIT $Limit;
"@
        }

        "raw" {
            Write-Header "Raw data"

            Invoke-Query @"
SELECT *
FROM scraping.raw_data
ORDER BY id DESC
LIMIT $Limit;
"@
        }

        "products" {
            Write-Header "Products"

            Invoke-Query @"
SELECT *
FROM $DbSchema.product
LIMIT $Limit;
"@
        }

        "prices" {
            Write-Header "Price history"

            Invoke-Query @"
SELECT *
FROM $DbSchema.price
ORDER BY created DESC
LIMIT $Limit;
"@
        }

        "ranking" {
            Write-Header "Product rankings"

            Invoke-Query @"
SELECT *
FROM $DbSchema.ranking
ORDER BY created DESC
LIMIT $Limit;
"@
        }

        "analytics" {
            Write-Header "Brand analytics"

            Invoke-Query @"
SELECT *
FROM $DbSchema.analytics
ORDER BY average_price DESC
LIMIT $Limit;
"@
        }

        "movements" {
            Write-Header "Price movements"

            Invoke-Query @"
SELECT *
FROM $DbSchema.price_movements
LIMIT $Limit;
"@
        }

        "dbt-debug" {
            Write-Header "dbt connection"

            Invoke-Dbt "debug"
        }

        "dbt-build" {
            Write-Header "dbt build"

            Invoke-Dbt "build"
        }

        "dbt-test" {
            Write-Header "dbt tests"

            Invoke-Dbt "test"
        }

        "dbt-docs" {
            Write-Header "dbt documentation"

            Invoke-Dbt @("docs", "generate")
        }

        "dbt-serve" {
            Write-Header "dbt documentation server"

            Write-Host "URL: http://localhost:8080" -ForegroundColor Green
            Write-Host "Press Ctrl+C to stop the server."
            Write-Host ""

            Invoke-Dbt @(
                "docs",
                "serve",
                "--host", "0.0.0.0",
                "--port", "8080",
                "--no-browser"
            )
        }
    }
}
finally {
    Pop-Location
}
