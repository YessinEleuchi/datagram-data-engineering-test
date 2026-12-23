from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path

from crawler.config import get_config
from crawler.crawler import crawl_category
from crawler.models import Product
from crawler.quality import run_quality_checks
from ingestion.database import get_connection


ROOT = Path("/app")
DATA_DIR = ROOT / "data"
RUNS_DIR = DATA_DIR / "runs"
REJECTS_DIR = DATA_DIR / "rejects"
LOGS_DIR = ROOT / "logs"


def log(message: str) -> None:
    timestamp = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    line = f"[{timestamp}] {message}"

    print(line, flush=True)

    LOGS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    with (
        LOGS_DIR / "pipeline.log"
    ).open(
        "a",
        encoding="utf-8",
    ) as file:
        file.write(
            line + "\n"
        )


def create_pipeline_run(
    run_id: uuid.UUID,
    source_url: str,
) -> None:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO scraping.scrape_runs (
                    run_id,
                    source_url,
                    status,
                    started_at
                )
                VALUES (
                    %s,
                    %s,
                    'running',
                    CURRENT_TIMESTAMP
                )
                """,
                (
                    run_id,
                    source_url,
                ),
            )

        connection.commit()


def update_run_after_crawl(
    run_id: uuid.UUID,
    extracted: int,
    valid: int,
    rejected: int,
    products_file: Path,
    rejects_file: Path,
) -> None:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE scraping.scrape_runs
                SET
                    records_extracted = %s,
                    records_valid = %s,
                    records_rejected = %s,
                    output_file = %s,
                    reject_file = %s
                WHERE run_id = %s
                """,
                (
                    extracted,
                    valid,
                    rejected,
                    str(
                        products_file.relative_to(
                            ROOT
                        )
                    ),
                    str(
                        rejects_file.relative_to(
                            ROOT
                        )
                    ),
                    run_id,
                ),
            )

        connection.commit()


def mark_pipeline_failed(
    run_id: uuid.UUID,
    error_message: str,
) -> None:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE scraping.scrape_runs
                SET
                    status = 'failed',
                    error_message = %s,
                    finished_at = CURRENT_TIMESTAMP
                WHERE run_id = %s
                """,
                (
                    f"Pipeline failure: {error_message}",
                    run_id,
                ),
            )

        connection.commit()


def mark_pipeline_success(
    run_id: uuid.UUID,
) -> None:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE scraping.scrape_runs
                SET
                    status = 'success',
                    error_message = NULL,
                    finished_at = CURRENT_TIMESTAMP
                WHERE run_id = %s
                """,
                (run_id,),
            )

        connection.commit()


def run_command(
    command: list[str],
    name: str,
) -> None:
    log(
        f"Starting step: {name}"
    )

    result = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"{name} failed "
            f"with exit code "
            f"{result.returncode}"
        )

    log(
        f"Completed step: {name}"
    )


async def crawl(
    run_id: uuid.UUID,
) -> Path:
    config = get_config()

    created_at = datetime.now()

    log(
        f"Crawl run started: {run_id}"
    )

    products_raw, page_results = (
        await crawl_category(config)
    )

    failed_pages = [
        result
        for result in page_results
        if result.error
    ]

    valid_products = []
    rejects = []

    for rank, raw in enumerate(
        products_raw,
        start=1,
    ):
        candidate = {
            **raw,
            "rank": rank,
            "created": created_at,
        }

        try:
            product = Product(
                **candidate
            )

            serialized = (
                product.model_dump(
                    mode="json"
                )
            )

            serialized["created"] = (
                created_at.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )

            valid_products.append(
                serialized
            )

        except Exception as exc:
            rejects.append(
                {
                    "record": candidate,
                    "error": str(exc),
                }
            )

    run_dir = (
        RUNS_DIR / str(run_id)
    )

    reject_dir = (
        REJECTS_DIR / str(run_id)
    )

    run_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    reject_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    products_file = (
        run_dir / "products.json"
    )

    rejects_file = (
        reject_dir / "rejects.json"
    )

    products_file.write_text(
        json.dumps(
            valid_products,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    rejects_file.write_text(
        json.dumps(
            rejects,
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    # Persist crawl information BEFORE
    # running the quality checks.
    update_run_after_crawl(
        run_id=run_id,
        extracted=len(products_raw),
        valid=len(valid_products),
        rejected=len(rejects),
        products_file=products_file,
        rejects_file=rejects_file,
    )

    quality_results = (
        run_quality_checks(
            products=valid_products,
            failed_pages=len(
                failed_pages
            ),
            previous_count=None,
        )
    )

    for result in quality_results:
        status = (
            "PASS"
            if result.passed
            else "FAIL"
        )

        log(
            f"DQ {status}: "
            f"{result.name} - "
            f"{result.message}"
        )

    if not all(
        result.passed
        for result in quality_results
    ):
        raise RuntimeError(
            "Crawler quality checks failed"
        )

    log(
        f"Crawl completed: "
        f"{len(valid_products)} "
        f"valid products"
    )

    return products_file


def ingest(
    products_file: Path,
    run_id: uuid.UUID,
) -> None:
    run_command(
        [
            sys.executable,
            "-m",
            "ingestion.ingest",
            str(
                products_file.relative_to(
                    ROOT
                )
            ),
            "--run-id",
            str(run_id),
        ],
        "ingestion",
    )


def dbt_build() -> None:
    run_command(
        [
            "dbt",
            "build",
            "--project-dir",
            "/app/dbt",
            "--profiles-dir",
            "/app/dbt",
        ],
        "dbt build",
    )


async def main() -> None:
    LOGS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    started = datetime.now()

    run_id = uuid.uuid4()

    # Read the raw environment value first.
    # This allows us to create the DB run even
    # if get_config() later rejects the config.
    source_url = os.getenv(
        "CATEGORY_URL",
        "",
    )

    log(
        "================================"
    )

    log(
        f"Pipeline started: {run_id}"
    )

    create_pipeline_run(
        run_id=run_id,
        source_url=source_url,
    )

    try:
        products_file = await crawl(
            run_id
        )

        ingest(
            products_file,
            run_id,
        )

        dbt_build()

        mark_pipeline_success(
            run_id
        )

    except Exception as exc:
        log(
            f"PIPELINE FAILED: {exc}"
        )

        try:
            mark_pipeline_failed(
                run_id=run_id,
                error_message=str(exc),
            )

        except Exception as status_exc:
            log(
                "Unable to update run status: "
                f"{status_exc}"
            )

        raise SystemExit(1)

    duration = (
        datetime.now() - started
    ).total_seconds()

    log(
        f"Pipeline completed successfully "
        f"in {duration:.2f}s"
    )


if __name__ == "__main__":
    asyncio.run(main())