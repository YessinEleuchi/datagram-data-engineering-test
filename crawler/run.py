from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from crawler.config import CrawlerConfig, get_config
from crawler.crawler import crawl_category
from crawler.models import Product


ROOT = Path(__file__).resolve().parents[1]
RUNS_DIR = ROOT / "data" / "runs"
REJECTS_DIR = ROOT / "data" / "rejects"


@dataclass
class CrawlOutput:
    products_file: Path
    rejects_file: Path
    extracted: int
    valid: int
    rejected: int
    failed_pages: int
    total_pages: int


def validate_products(
    raw_products: list[dict],
    created_at: datetime,
) -> tuple[list[dict], list[dict]]:
    """Split raw records into valid products and rejects with their reason."""
    created = created_at.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    valid: list[dict] = []
    rejects: list[dict] = []
    seen_ids: set[int] = set()

    for raw in raw_products:
        candidate = {
            **raw,
            "created": created,
        }

        try:
            product = Product(**candidate)

        except ValidationError as exc:
            reason = "; ".join(
                f"{'.'.join(map(str, error['loc']))}: "
                f"{error['msg']}"
                for error in exc.errors()
            )

            rejects.append(
                {"record": candidate, "reason": reason}
            )
            continue

        # The listing can shift between two page requests and
        # show the same product twice: the best rank is kept.
        if product.id in seen_ids:
            rejects.append(
                {
                    "record": candidate,
                    "reason": "id: duplicate product in the same run",
                }
            )
            continue

        seen_ids.add(product.id)

        valid.append(
            {
                **product.model_dump(mode="json"),
                "created": created,
            }
        )

    return valid, rejects


def write_json(
    file_path: Path,
    records: list[dict],
) -> None:
    file_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path.write_text(
        json.dumps(
            records,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


async def run_crawl(
    config: CrawlerConfig,
    run_id: uuid.UUID,
) -> CrawlOutput:
    created_at = datetime.now()

    raw_products, page_results = await crawl_category(
        config
    )

    valid, rejects = validate_products(
        raw_products,
        created_at,
    )

    products_file = (
        RUNS_DIR / str(run_id) / "products.json"
    )

    rejects_file = (
        REJECTS_DIR / str(run_id) / "rejects.json"
    )

    write_json(products_file, valid)
    write_json(rejects_file, rejects)

    return CrawlOutput(
        products_file=products_file,
        rejects_file=rejects_file,
        extracted=len(raw_products),
        valid=len(valid),
        rejected=len(rejects),
        failed_pages=sum(
            1
            for result in page_results
            if result.error
        ),
        total_pages=len(page_results),
    )


def main() -> None:
    output = asyncio.run(
        run_crawl(
            config=get_config(),
            run_id=uuid.uuid4(),
        )
    )

    print(f"Pages: {output.total_pages} ({output.failed_pages} failed)")
    print(f"Products: {output.valid} valid, {output.rejected} rejected")
    print(f"Products file: {output.products_file}")
    print(f"Reject file: {output.rejects_file}")


if __name__ == "__main__":
    main()
