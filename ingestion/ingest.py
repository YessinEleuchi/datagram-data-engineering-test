from __future__ import annotations

import argparse
import hashlib
import json
import os
import uuid
from datetime import datetime
from pathlib import Path

from crawler.quality import run_quality_checks
from ingestion.database import get_connection


def calculate_file_hash(
    file_path: Path,
) -> str:
    sha256 = hashlib.sha256()

    with file_path.open("rb") as file:
        while chunk := file.read(8192):
            sha256.update(chunk)

    return sha256.hexdigest()


def load_products(
    file_path: Path,
) -> list[dict]:
    with file_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(
            "Products file must contain a JSON array"
        )

    return data


def find_existing_successful_run(
    file_hash: str,
):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    run_id,
                    records_loaded,
                    finished_at
                FROM scraping.scrape_runs
                WHERE
                    file_hash = %s
                    AND status = 'success'
                LIMIT 1
                """,
                (file_hash,),
            )

            return cursor.fetchone()


def get_previous_successful_count() -> int | None:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT records_loaded
                FROM scraping.scrape_runs
                WHERE status = 'success'
                ORDER BY finished_at DESC
                LIMIT 1
                """
            )

            row = cursor.fetchone()

            if row is None:
                return None

            return row[0]


def create_run(
    run_id: uuid.UUID,
    source_url: str,
    file_hash: str,
    output_file: str,
    records_extracted: int,
) -> None:
    """
    Used only when ingestion is executed standalone.

    In orchestrated mode the run already exists because
    run_pipeline.py creates it before the crawler starts.
    """
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO scraping.scrape_runs (
                    run_id,
                    source_url,
                    status,
                    started_at,
                    records_extracted,
                    output_file,
                    file_hash
                )
                VALUES (
                    %s,
                    %s,
                    'running',
                    CURRENT_TIMESTAMP,
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    run_id,
                    source_url,
                    records_extracted,
                    output_file,
                    file_hash,
                ),
            )

        connection.commit()


def prepare_orchestrated_run(
    run_id: uuid.UUID,
    file_hash: str,
    records_extracted: int,
) -> None:
    """
    Attach ingestion metadata to a run that was already
    created by the pipeline orchestrator.
    """
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE scraping.scrape_runs
                SET
                    file_hash = %s,
                    records_extracted = %s
                WHERE
                    run_id = %s
                    AND status = 'running'
                """,
                (
                    file_hash,
                    records_extracted,
                    run_id,
                ),
            )

            if cursor.rowcount != 1:
                raise RuntimeError(
                    f"Running scrape run not found: {run_id}"
                )

        connection.commit()


def update_loaded_count(
    run_id: uuid.UUID,
    valid_count: int,
    loaded_count: int,
) -> None:
    """
    In orchestrated mode ingestion does NOT mark the
    pipeline successful.

    dbt still needs to run after this step.
    """
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE scraping.scrape_runs
                SET
                    records_valid = %s,
                    records_loaded = %s
                WHERE run_id = %s
                """,
                (
                    valid_count,
                    loaded_count,
                    run_id,
                ),
            )

        connection.commit()


def update_quality_failure_counts(
    run_id: uuid.UUID,
    valid_count: int,
) -> None:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE scraping.scrape_runs
                SET
                    records_valid = %s,
                    records_loaded = 0
                WHERE run_id = %s
                """,
                (
                    valid_count,
                    run_id,
                ),
            )

        connection.commit()


def mark_run_failed(
    run_id: uuid.UUID,
    message: str,
    valid_count: int,
) -> None:
    """
    Used by standalone ingestion.

    In orchestrated mode the outer pipeline is responsible
    for the final failed status.
    """
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE scraping.scrape_runs
                SET
                    status = 'failed',
                    finished_at = CURRENT_TIMESTAMP,
                    records_valid = %s,
                    records_loaded = 0,
                    error_message = %s
                WHERE run_id = %s
                """,
                (
                    valid_count,
                    message,
                    run_id,
                ),
            )

        connection.commit()


def insert_products(
    run_id: uuid.UUID,
    products: list[dict],
) -> int:
    inserted = 0

    sql = """
        INSERT INTO scraping.raw_data (
            run_id,
            product_id,
            name,
            price,
            price_old,
            brand,
            rank,
            image_url,
            product_url,
            created
        )
        VALUES (
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s
        )
        ON CONFLICT (
            run_id,
            product_id
        )
        DO NOTHING
    """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            for product in products:
                created = datetime.strptime(
                    product["created"],
                    "%Y-%m-%d %H:%M:%S",
                )

                cursor.execute(
                    sql,
                    (
                        run_id,
                        product["id"],
                        product["name"],
                        product["price"],
                        product.get("priceOld"),
                        product["brand"],
                        product["rank"],
                        product["imageUrl"],
                        product["productUrl"],
                        created,
                    ),
                )

                inserted += cursor.rowcount

        connection.commit()

    return inserted


def mark_run_success(
    run_id: uuid.UUID,
    valid_count: int,
    loaded_count: int,
) -> None:
    """
    Used only by standalone ingestion.

    The orchestrated pipeline becomes successful only
    after dbt build succeeds.
    """
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE scraping.scrape_runs
                SET
                    status = 'success',
                    finished_at = CURRENT_TIMESTAMP,
                    records_valid = %s,
                    records_loaded = %s,
                    error_message = NULL
                WHERE run_id = %s
                """,
                (
                    valid_count,
                    loaded_count,
                    run_id,
                ),
            )

        connection.commit()


def ingest(
    file_path: Path,
    run_id: uuid.UUID | None = None,
) -> None:
    if not file_path.exists():
        raise FileNotFoundError(
            f"File not found: {file_path}"
        )

    # If a run_id is supplied by run_pipeline.py,
    # ingestion is part of a complete orchestrated run.
    orchestrated = run_id is not None

    products = load_products(
        file_path
    )

    file_hash = calculate_file_hash(
        file_path
    )

    print(
        f"File: {file_path}"
    )

    print(
        f"SHA256: {file_hash}"
    )

    # ----------------------------------------
    # Idempotence
    # ----------------------------------------

    existing = (
        find_existing_successful_run(
            file_hash
        )
    )

    if existing:
        print()
        print(
            "File already loaded successfully."
        )

        print(
            f"Existing run: {existing[0]}"
        )

        print(
            f"Records loaded: {existing[1]}"
        )

        if orchestrated:
            # A scrape_run already exists for this pipeline.
            # Do not silently turn it into another successful
            # run for the exact same input file.
            raise RuntimeError(
                "Input file was already loaded "
                f"successfully by run {existing[0]}"
            )

        print(
            "Skipping ingestion."
        )

        return

    # ----------------------------------------
    # Previous successful run
    # ----------------------------------------

    previous_count = (
        get_previous_successful_count()
    )

    print(
        f"Previous successful count: "
        f"{previous_count}"
    )

    # ----------------------------------------
    # Run initialization
    # ----------------------------------------

    if orchestrated:
        assert run_id is not None

        prepare_orchestrated_run(
            run_id=run_id,
            file_hash=file_hash,
            records_extracted=len(products),
        )

        print(
            f"Using pipeline run: {run_id}"
        )

    else:
        run_id = uuid.uuid4()

        source_url = os.getenv(
            "CATEGORY_URL"
        )

        if not source_url:
            raise ValueError(
                "CATEGORY_URL is required"
            )

        create_run(
            run_id=run_id,
            source_url=source_url,
            file_hash=file_hash,
            output_file=str(file_path),
            records_extracted=len(products),
        )

        print(
            f"Run created: {run_id}"
        )

    # ----------------------------------------
    # Data quality checks
    # ----------------------------------------

    quality_results = (
        run_quality_checks(
            products=products,
            failed_pages=0,
            previous_count=previous_count,
        )
    )

    print()
    print(
        "----- DATA QUALITY -----"
    )

    for result in quality_results:
        status = (
            "PASS"
            if result.passed
            else "FAIL"
        )

        print(
            f"[{status}] "
            f"{result.name}: "
            f"{result.message}"
        )

    quality_passed = all(
        result.passed
        for result in quality_results
    )

    # ----------------------------------------
    # Failed quality
    # ----------------------------------------

    if not quality_passed:
        failed_checks = [
            result.name
            for result in quality_results
            if not result.passed
        ]

        message = (
            "Data quality checks failed: "
            + ", ".join(
                failed_checks
            )
        )

        if orchestrated:
            update_quality_failure_counts(
                run_id=run_id,
                valid_count=len(products),
            )

        else:
            mark_run_failed(
                run_id=run_id,
                message=message,
                valid_count=len(products),
            )

        print()
        print(
            "Ingestion aborted."
        )

        # IMPORTANT:
        # do not return silently.
        # The orchestrator must receive a failure.
        raise RuntimeError(
            message
        )

    # ----------------------------------------
    # Insert raw_data
    # ----------------------------------------

    try:
        inserted = insert_products(
            run_id=run_id,
            products=products,
        )

        if orchestrated:
            # The pipeline is still running.
            # dbt build comes next.
            update_loaded_count(
                run_id=run_id,
                valid_count=len(products),
                loaded_count=inserted,
            )

        else:
            mark_run_success(
                run_id=run_id,
                valid_count=len(products),
                loaded_count=inserted,
            )

    except Exception as exc:
        if not orchestrated:
            mark_run_failed(
                run_id=run_id,
                message=str(exc),
                valid_count=len(products),
            )

        raise

    # ----------------------------------------
    # Summary
    # ----------------------------------------

    print()
    print(
        "----- INGESTION SUMMARY -----"
    )

    print(
        f"Run ID: {run_id}"
    )

    print(
        f"Products in file: "
        f"{len(products)}"
    )

    print(
        f"Rows inserted: "
        f"{inserted}"
    )

    if orchestrated:
        print(
            "Status: ingestion completed "
            "(pipeline still running)"
        )

    else:
        print(
            "Status: success"
        )


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Load crawler JSON data "
            "into PostgreSQL."
        )
    )

    parser.add_argument(
        "products_file",
        help="Path to products.json",
    )

    parser.add_argument(
        "--run-id",
        type=uuid.UUID,
        default=None,
        help=(
            "Existing scrape run UUID "
            "created by the orchestrator."
        ),
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    ingest(
        file_path=Path(
            args.products_file
        ),
        run_id=args.run_id,
    )


if __name__ == "__main__":
    main()