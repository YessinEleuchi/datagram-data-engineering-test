
# Technical Decisions

Each decision gives the choice, the rejected alternative and the reason.

| Topic | Decisions |
|---|---|
| Crawler | 1, 2, 3, 15 |
| Storage and checks | 4, 5, 6, 7, 11, 14 |
| dbt | 8, 9, 16, 17, 18, 19, 20 |
| Docker, scheduling and delivery | 10, 12, 13, 21, 22 |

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

Keep a unique `(run_id, product_id)` constraint so that a product
cannot appear twice in the same run.

**Rejected alternative:** Rely exclusively on row-level
conflict handling or create a new run for every attempt
to ingest the same file.

**Reason:** File-level hashing prevents redundant ingestion
of identical input files.

Independent scheduled observations remain preserved even
when product values do not change, because they represent
different observation times.

**Limit:** The hash covers the exact bytes of the file. The same
records saved with another JSON format are loaded as a new run,
and the `(run_id, product_id)` constraint does not prevent it.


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

**Limit:** This applies to `product`, `price`, `ranking` and
`price_movements`. The SCD Type 2 snapshot is different: see
decision 18.


## 10. Secure credential management

**Decision:** Supply database credentials through runtime
environment variables.

Store local credentials in an untracked `.env` file and
manage Docker Hub authentication through GitHub Actions
variables and secrets.

Require `POSTGRES_PASSWORD`: Docker Compose stops with an
explicit message when it is missing.

Generate temporary database credentials for CI executions.

**Rejected alternative:** Commit real credentials to
source control, embed credentials in Docker images,
provide a default password, or reuse local credentials in CI.

**Reason:** Runtime configuration reduces credential
exposure and separates local and CI environments. The cost is
one manual step before the first start, documented in the README.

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


## 15. Duplicated products in one crawl

**Decision:** When a product appears twice in the same crawl, keep
the first occurrence, which has the best rank, and write the other
one to the reject file.

**Rejected alternative:** Fail the run, or keep both records.

**Reason:** The listing can move between two page requests and show
the same product twice. This is not an error of the whole run, and
the models need one row per product per run.


## 16. Products without a discount in `analytics`

**Decision:** Keep the products that have no discount: `price_old` is
null, or not greater than `price`.

**Rejected alternative:** Exclude the products without a discount and
calculate the averages on discounted products only.

**Reason:** "Filters products without a discount" can be read both
ways. The next condition, "Filters products in the first half of the
rankings", uses the same verb for the products to keep, so both
conditions are read the same way. In the submitted data, the other
reading would leave at most 15 products of 645.


## 17. Definition of `discount` and `price_change`

**Decision:** Store `discount` as an amount in DT, equal to 0 without
a promotion. Set `price_change` to null on the first observation of a
product.

**Rejected alternative:** Store `discount` as a percentage, and set the
first `price_change` to 0.

**Reason:** The amount uses the same unit as the other price columns,
and the percentage can be calculated from it. A null separates "no
previous run" from "the price did not change", which is 0.


## 18. Product history

**Decision:** Keep the current state in `product`, and the history of
name, brand and URLs in a dbt snapshot with the `check` strategy.

**Rejected alternative:** Use the `timestamp` strategy on `updated`.

**Reason:** `updated` changes at every run because it is the last time
the product was seen. The `timestamp` strategy would create a new
version at every run, even without an attribute change.

**Limit:** The snapshot reads the current state of `product`. When an
older run is loaded after a newer one, its old attribute values are not
added to the history. They remain available in `scraping.raw_data`.
Rebuilding the history from `raw_data` would remove this limit.


## 19. Selection of the rows to merge

**Decision:** Find the new rows by comparing their `id` with the target
table. For `price`, also update the rows whose `price_change` is
different.

**Rejected alternative:** Rewrite the complete history at every run.

**Reason:** Late runs are found whatever their date, and a second
execution without new data has no row to write.


## 20. Real database constraints

**Decision:** Create the primary and foreign keys in PostgreSQL with
dbt contracts, and test them with dbt. `product` is incremental so that
the table referenced by the foreign keys is not dropped at every run.

**Rejected alternative:** Use dbt tests only.

**Reason:** The tests detect an error after the load, while the
constraints prevent it.


## 21. One container for the application

**Decision:** Run the crawler, the ingestion and dbt in one `pipeline`
container, next to the `postgres` container.

**Rejected alternative:** One container per step.

**Reason:** The steps always run one after the other. One process can
stop at the first failure and record it in `scrape_runs`, without
communication between containers.


## 22. Cron and Python orchestration

**Decision:** Start the pipeline with cron. `run_pipeline.py` manages the
order of the steps and the status of the run. The schedule comes from
`CRON_SCHEDULE` and is every two hours by default.

**Rejected alternative:** Four separate cron jobs, or an orchestrator
such as Airflow.

**Reason:** The assignment asks for cron. Separate jobs would not know
whether the previous step succeeded, and an orchestrator would add
services for a sequence of four steps.

**Limit:** Nothing prevents two runs from overlapping, and a run
interrupted by a container stop keeps the status `running`.
