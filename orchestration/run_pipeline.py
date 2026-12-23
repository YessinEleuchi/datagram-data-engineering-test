from __future__ import annotations

import asyncio
import os
import subprocess
import uuid
from datetime import datetime
from pathlib import Path

from crawler.config import get_config
from crawler.run import CrawlOutput, run_crawl
from ingestion.ingest import (
    calculate_file_hash,
    check_products,
    insert_products,
    load_products,
)
from ingestion.runs import (
    create_run,
    finish_run,
    update_crawl_result,
)


ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / "logs" / "pipeline.log"


def log(message: str) -> None:
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"

    print(line, flush=True)

    LOG_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with LOG_FILE.open("a", encoding="utf-8") as file:
        file.write(line + "\n")


def crawl(run_id: uuid.UUID) -> CrawlOutput:
    output = asyncio.run(
        run_crawl(
            config=get_config(),
            run_id=run_id,
        )
    )

    update_crawl_result(
        run_id=run_id,
        extracted=output.extracted,
        valid=output.valid,
        rejected=output.rejected,
        output_file=output.products_file.relative_to(ROOT).as_posix(),
        reject_file=output.rejects_file.relative_to(ROOT).as_posix(),
    )

    log(
        f"Products: {output.valid} valid, "
        f"{output.rejected} rejected - "
        f"pages: {output.total_pages}, "
        f"{output.failed_pages} failed"
    )

    return output


def dbt_build() -> None:
    subprocess.run(
        [
            "dbt",
            "build",
            "--project-dir",
            str(ROOT / "dbt"),
            "--profiles-dir",
            str(ROOT / "dbt"),
        ],
        check=True,
    )


def main() -> None:
    run_id = uuid.uuid4()
    source_url = os.getenv("CATEGORY_URL", "")

    log(f"Pipeline started: {run_id}")

    create_run(run_id, source_url)

    step = "crawl"

    try:
        log("Step: crawl")
        output = crawl(run_id)
        products = load_products(output.products_file)

        step = "checks"
        log("Step: checks")

        check_products(
            products=products,
            source_url=source_url,
            failed_pages=output.failed_pages,
            total_pages=output.total_pages,
            extracted=output.extracted,
            rejected=output.rejected,
            max_rejection_rate=float(
                os.getenv("MAX_REJECTION_RATE", "0.10")
            ),
        )

        step = "ingest"
        log("Step: ingest")
        insert_products(
            run_id=run_id,
            products=products,
            file_hash=calculate_file_hash(
                output.products_file
            ),
        )

        step = "dbt build"
        log("Step: dbt build")
        dbt_build()

    except Exception as exc:
        log(f"Pipeline failed at step {step}: {exc}")
        finish_run(
            run_id,
            error_message=f"{step}: {exc}",
        )
        raise SystemExit(1)

    finish_run(run_id)

    log(f"Pipeline succeeded: {run_id}")


if __name__ == "__main__":
    main()
