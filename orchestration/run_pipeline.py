from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path

from crawler.config import get_config
from crawler.crawler import crawl_category
from crawler.models import Product
from crawler.quality import run_quality_checks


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


async def crawl() -> Path:
    config = get_config()

    run_id = uuid.uuid4()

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
        ],
        "ingestion",
    )


def dbt_build() -> None:
    run_command(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "dbt",
            "dbt",
            "build",
            "--profiles-dir",
            ".",
        ],
        "dbt build",
    )


async def main() -> None:
    LOGS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    started = datetime.now()

    log(
        "================================"
    )

    log(
        "Pipeline started"
    )

    try:
        products_file = (
            await crawl()
        )

        ingest(
            products_file
        )

        dbt_build()

    except Exception as exc:
        log(
            f"PIPELINE FAILED: {exc}"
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