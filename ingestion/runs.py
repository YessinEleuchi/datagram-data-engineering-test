"""Read and write access to scraping.scrape_runs."""

from __future__ import annotations

import uuid

from ingestion.database import get_connection


def create_run(
    run_id: uuid.UUID,
    source_url: str,
) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO scraping.scrape_runs (
                run_id,
                source_url,
                status
            )
            VALUES (%s, %s, 'running')
            """,
            (run_id, source_url),
        )


def update_crawl_result(
    run_id: uuid.UUID,
    extracted: int,
    valid: int,
    rejected: int,
    output_file: str,
    reject_file: str | None,
) -> None:
    with get_connection() as connection:
        connection.execute(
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
                output_file,
                reject_file,
                run_id,
            ),
        )


def finish_run(
    run_id: uuid.UUID,
    error_message: str | None = None,
) -> None:
    """Mark the run failed when an error is given, successful otherwise."""
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE scraping.scrape_runs
            SET
                status = %s,
                error_message = %s,
                finished_at = CURRENT_TIMESTAMP
            WHERE run_id = %s
            """,
            (
                "failed" if error_message else "success",
                error_message,
                run_id,
            ),
        )


def find_run_by_file_hash(
    file_hash: str,
) -> uuid.UUID | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT run_id
            FROM scraping.scrape_runs
            WHERE
                file_hash = %s
                AND records_loaded > 0
            """,
            (file_hash,),
        ).fetchone()

    return row[0] if row else None


def get_previous_count(
    source_url: str,
) -> int | None:
    """Product count of the latest loaded run of the same category."""
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT records_loaded
            FROM scraping.scrape_runs
            WHERE
                source_url = %s
                AND records_loaded > 0
            ORDER BY started_at DESC
            LIMIT 1
            """,
            (source_url,),
        ).fetchone()

    return row[0] if row else None
