
# Technical Decisions

## 1. Lightweight HTTP-based crawling

**Decision:** Use `httpx`, BeautifulSoup, and lxml to extract
products directly from the HTML returned by the website.

**Rejected alternative:** Use browser automation with
Selenium or Playwright.

**Reason:** The required product information is available
in the server-rendered HTML. Browser automation would
introduce unnecessary resource consumption and complexity.


## 2. Crawler execution limits

**Decision:** Use the following configurable defaults:

- Concurrency: 5
- Requests per second: 2
- Request timeout: 20 seconds
- Maximum request attempts: 4

**Rejected alternative:** Maximize concurrency or hardcode
execution limits in the application.

**Reason:** These settings balance extraction performance,
responsible website access, and recovery from temporary
network failures.

Runtime configuration allows these parameters to be adjusted
without rebuilding the application image.


## 3. Pagination failure recovery

**Decision:** Attempt pagination discovery from the second
page when the first page fails after retries.

Abort the crawl if pagination cannot be reliably determined.

**Rejected alternative:** Abort immediately when the first
page fails or use a hardcoded page count as a fallback.

**Reason:** A temporary failure on the first page should not
prevent the remaining catalog from being collected.

However, guessing the number of pages could silently
produce an incomplete dataset.


## 4. Preserve raw source data

**Decision:** Preserve extracted source values in
`scraping.raw_data` without applying speculative corrections.

Perform deterministic normalization downstream.

**Rejected alternative:** Automatically correct ambiguous
source values during extraction or ingestion.

**Reason:** Speculative corrections may introduce incorrect
assumptions and reduce source fidelity.

Separating raw values from business transformations improves
traceability and makes normalization rules easier to review.


## 5. Idempotent file ingestion

**Decision:** Use the SHA-256 hash of a JSON file to detect
previously loaded files during standalone ingestion.

Maintain a unique `(run_id, product_id)` constraint as an
additional row-level safeguard.

**Rejected alternative:** Rely exclusively on row-level
conflict handling or create a new run for every attempt
to ingest the same file.

**Reason:** File-level hashing prevents redundant ingestion
of identical input files.

Independent scheduled observations remain preserved even
when product values do not change, because they represent
different observation times.


## 6. Data quality thresholds

**Decision:** Reject a dataset when:

- Its valid product count differs by more than 30% from
  the latest loaded run for the same category.
- Its rejection rate exceeds the configured threshold
  of 10% by default.
- Its number of failed pages exceeds the permitted
  tolerance of 10%, with at least one failed page allowed.

**Rejected alternative:** Require perfect completeness,
accept all partial results, or require an identical
product count between consecutive runs.

**Reason:** The catalog may legitimately evolve and
temporary page failures may occur.

These thresholds provide a balance between data availability
and quality. They are empirical safeguards rather than
guarantees of source completeness.


## 7. Separate raw and transformed schemas

**Decision:** Keep raw ingestion data in the `scraping`
schema and transformed datasets in the `analytics` schema.

**Rejected alternative:** Store raw and transformed data
together in the same schema.

**Reason:** Schema separation establishes clearer boundaries
between ingestion and transformation, improves data lineage,
and reduces the risk of accidental modification of raw records.


## 8. Deterministic observation identifiers

**Decision:** Generate price and ranking identifiers using
a deterministic hash of the run identifier and product
identifier.

**Rejected alternative:** Generate random UUIDs during
each dbt execution or use the product identifier alone.

**Reason:** Deterministic identifiers remain stable when
the same observations are processed again.

Using the product identifier alone would prevent multiple
historical observations of the same product from being
stored independently.


## 9. Handling late-arriving observations

**Decision:** Determine product state and price history
using observation timestamps rather than ingestion order.

Calculate price changes using SQL window functions and
update existing observations when a late-arriving record
changes their previous-price reference.

**Rejected alternative:** Process observations exclusively
in ingestion order or filter incremental records using
only the latest processed timestamp.

**Reason:** Older observations may arrive after newer ones.

An ingestion-order approach could produce incorrect price
changes or overwrite a more recent product state.

Reevaluating affected observations preserves chronological
consistency without requiring a full table replacement.


## 10. Secure credential management

**Decision:** Supply database credentials through runtime
environment variables.

Store local credentials in an untracked `.env` file and
manage Docker Hub authentication through GitHub Actions
variables and secrets.

Generate temporary database credentials for CI executions.

**Rejected alternative:** Commit real credentials to
source control, embed credentials in Docker images,
or reuse local credentials in CI.

**Reason:** Runtime configuration reduces credential
exposure and separates local and CI environments.

A production deployment would require stronger secret
management and access controls.


## 11. Persistent database storage

**Decision:** Store PostgreSQL data in a named Docker volume
independent of the application container lifecycle.

**Rejected alternative:** Store database files exclusively
inside the container's writable filesystem.

**Reason:** Persistent storage preserves historical
observations and run records when application containers
are restarted, rebuilt, or replaced.


## 12. Lightweight operational CLI

**Decision:** Provide a PowerShell command wrapper through
`pipeline.ps1` for common pipeline, infrastructure,
database, testing, and dbt operations.

**Rejected alternative:** Require repeated long Docker
Compose commands or introduce a dedicated CLI framework.

**Reason:** The wrapper simplifies local development,
operational inspection, onboarding, and demonstration
without adding application runtime dependencies.

Standard Docker Compose commands remain available for
users on other operating systems.


## 13. Automated validation and releases

**Decision:** Use GitHub Actions to validate the pipeline
and publish Docker images on versioned Git release tags.

Publish the application image validated during the CI workflow.

**Rejected alternative:** Build and publish Docker images
manually or automatically publish an image for every commit.

**Reason:** Automated validation reduces manual errors.

Release tags establish an explicit relationship between
the source code and its distributed Docker image.

Separating validation from release publication avoids
creating unnecessary image versions.


## 14. Automatic database initialization

**Decision:** Initialize the PostgreSQL schema automatically
during application container startup, before starting cron.

Use psycopg with bounded connection retries, transactional
schema initialization, and additive SQL instructions.

**Rejected alternative:** Require users to execute
`schema.sql` manually or rely exclusively on PostgreSQL
initialization scripts mounted from the local repository.

**Reason:** Automatic initialization improves the portability
of the published Docker image and simplifies deployment
on a new machine.

Idempotent schema instructions preserve existing data
when initialization is repeated.

If database connectivity or schema initialization fails,
the application process exits before starting cron.

Incompatible legacy database schemas may still require
explicit migrations.
