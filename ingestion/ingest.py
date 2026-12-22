from __future__ import annotations

import hashlib
import json
import os
import sys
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


def mark_run_failed(
    run_id: uuid.UUID,
    message: str,
    valid_count: int,
) -> None:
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
) -> None:
    if not file_path.exists():
        raise FileNotFoundError(
            f"File not found: {file_path}"
        )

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
    # Create run
    # ----------------------------------------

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

        mark_run_failed(
            run_id=run_id,
            message=message,
            valid_count=len(products),
        )

        print()
        print(
            "Ingestion aborted."
        )

        print(
            "Run marked as failed."
        )

        return

    # ----------------------------------------
    # Insert raw_data
    # ----------------------------------------

    try:
        inserted = insert_products(
            run_id=run_id,
            products=products,
        )

        mark_run_success(
            run_id=run_id,
            valid_count=len(products),
            loaded_count=inserted,
        )

    except Exception as exc:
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

    print(
        "Status: success"
    )


def main() -> None:
    if len(sys.argv) != 2:
        print(
            "Usage:"
        )

        print(
            "python -m ingestion.ingest "
            "<products.json>"
        )

        raise SystemExit(1)

    file_path = Path(
        sys.argv[1]
    )

    ingest(
        file_path
    )


if __name__ == "__main__":
    main()