import os
from dataclasses import dataclass


@dataclass(frozen=True)
class CrawlerConfig:
    category_url: str
    concurrency: int
    requests_per_second: float
    timeout_seconds: float
    max_retries: int


def get_config() -> CrawlerConfig:
    category_url = os.getenv("CATEGORY_URL")

    if not category_url:
        raise ValueError(
            "CATEGORY_URL environment variable is required"
        )

    return CrawlerConfig(
        category_url=category_url,
        concurrency=int(
            os.getenv("CRAWLER_CONCURRENCY", "5")
        ),
        requests_per_second=float(
            os.getenv("REQUESTS_PER_SECOND", "2")
        ),
        timeout_seconds=float(
            os.getenv("REQUEST_TIMEOUT_SECONDS", "20")
        ),
        max_retries=int(
            os.getenv("MAX_RETRIES", "4")
        ),
    )