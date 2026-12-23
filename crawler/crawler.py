
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

import httpx

from crawler.config import CrawlerConfig
from crawler.pagination import (
    build_page_url,
    detect_last_page,
)
from crawler.parser import parse_products


@dataclass
class PageResult:
    page_number: int
    products: list[dict]
    error: str | None = None
    last_page: int | None = None


class RateLimiter:
    def __init__(
        self,
        requests_per_second: float,
    ) -> None:
        if requests_per_second <= 0:
            raise ValueError(
                "requests_per_second must be > 0"
            )

        self.interval = (
            1.0 / requests_per_second
        )

        self._lock = asyncio.Lock()
        self._last_request_at = 0.0

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()

            elapsed = (
                now - self._last_request_at
            )

            wait_time = (
                self.interval - elapsed
            )

            if wait_time > 0:
                await asyncio.sleep(
                    wait_time
                )

            self._last_request_at = (
                time.monotonic()
            )


async def fetch_with_retry(
    client: httpx.AsyncClient,
    url: str,
    config: CrawlerConfig,
    rate_limiter: RateLimiter,
) -> str:
    last_error: Exception | None = None

    for attempt in range(
        1,
        config.max_retries + 1,
    ):
        try:
            await rate_limiter.wait()

            response = await client.get(url)

            if response.status_code == 429:
                raise httpx.HTTPStatusError(
                    "HTTP 429 Too Many Requests",
                    request=response.request,
                    response=response,
                )

            if 500 <= response.status_code <= 599:
                raise httpx.HTTPStatusError(
                    (
                        "Server error "
                        f"{response.status_code}"
                    ),
                    request=response.request,
                    response=response,
                )

            response.raise_for_status()

            return response.text

        except (
            httpx.TimeoutException,
            httpx.TransportError,
            httpx.HTTPStatusError,
        ) as exc:
            last_error = exc

            retryable = False

            if isinstance(
                exc,
                (
                    httpx.TimeoutException,
                    httpx.TransportError,
                ),
            ):
                retryable = True

            elif (
                isinstance(
                    exc,
                    httpx.HTTPStatusError,
                )
                and exc.response is not None
            ):
                status_code = (
                    exc.response.status_code
                )

                retryable = (
                    status_code == 429
                    or 500 <= status_code <= 599
                )

            if not retryable:
                raise

            if attempt >= config.max_retries:
                break

            backoff_seconds = (
                2 ** (attempt - 1)
            )

            print(
                f"[retry] {url} "
                f"attempt={attempt} "
                f"waiting={backoff_seconds}s "
                f"reason={exc}"
            )

            await asyncio.sleep(
                backoff_seconds
            )

    raise RuntimeError(
        f"Failed after "
        f"{config.max_retries} attempts: "
        f"{url}. Last error: {last_error}"
    ) from last_error


async def fetch_page(
    page_number: int,
    page_url: str,
    client: httpx.AsyncClient,
    config: CrawlerConfig,
    rate_limiter: RateLimiter,
    semaphore: asyncio.Semaphore,
) -> PageResult:
    async with semaphore:
        try:
            html = await fetch_with_retry(
                client=client,
                url=page_url,
                config=config,
                rate_limiter=rate_limiter,
            )

            products = parse_products(
                html,
                config.category_url,
            )

            if not products:
                raise ValueError(
                    "No product found on page"
                )

            last_page = detect_last_page(
                html
            )

            return PageResult(
                page_number=page_number,
                products=products,
                last_page=last_page,
            )

        except Exception as exc:
            return PageResult(
                page_number=page_number,
                products=[],
                error=str(exc),
            )


async def crawl_category(
    config: CrawlerConfig,
) -> tuple[list[dict], list[PageResult]]:

    timeout = httpx.Timeout(
        config.timeout_seconds
    )

    limits = httpx.Limits(
        max_connections=config.concurrency,
        max_keepalive_connections=(
            config.concurrency
        ),
    )

    rate_limiter = RateLimiter(
        config.requests_per_second
    )

    semaphore = asyncio.Semaphore(
        config.concurrency
    )

    async with httpx.AsyncClient(
        timeout=timeout,
        limits=limits,
        follow_redirects=True,
        headers={
            "User-Agent": (
                "Mozilla/5.0 "
                "(compatible; "
                "DatagramDataEngineeringTest/1.0)"
            )
        },
    ) as client:

        page_results: list[PageResult] = []

        # 1. Fetch the first page safely.

        first_result = await fetch_page(
            page_number=1,
            page_url=config.category_url,
            client=client,
            config=config,
            rate_limiter=rate_limiter,
            semaphore=semaphore,
        )

        page_results.append(
            first_result
        )

        discovery_result = first_result

        # 2. Recover pagination from page 2
        # if page 1 fails after all retries.

        if first_result.error:
            print(
                "[warning] Page 1 failed: "
                f"{first_result.error}"
            )

            print(
                "[fallback] Trying page 2 "
                "for pagination discovery."
            )

            second_result = await fetch_page(
                page_number=2,
                page_url=build_page_url(
                    config.category_url,
                    2,
                ),
                client=client,
                config=config,
                rate_limiter=rate_limiter,
                semaphore=semaphore,
            )

            page_results.append(
                second_result
            )

            if second_result.error:
                raise RuntimeError(
                    "Pagination discovery failed: "
                    "both page 1 and page 2 failed. "
                    f"Page 1: {first_result.error}. "
                    f"Page 2: {second_result.error}."
                )

            discovery_result = second_result

            print(
                "[fallback] Pagination recovered "
                "from page 2."
            )

        # 3. Determine the total number of pages.

        last_page = discovery_result.last_page

        if (
            last_page is None
            or last_page < discovery_result.page_number
        ):
            raise RuntimeError(
                "Unable to reliably determine "
                "pagination."
            )

        print(
            f"Detected pages: {last_page}"
        )

        # 4. Identify pages already attempted
        # to avoid duplicate HTTP requests.

        attempted_pages = {
            result.page_number
            for result in page_results
        }

        tasks = []

        for page_number in range(
            1,
            last_page + 1,
        ):
            if page_number in attempted_pages:
                continue

            page_url = build_page_url(
                config.category_url,
                page_number,
            )

            tasks.append(
                fetch_page(
                    page_number=page_number,
                    page_url=page_url,
                    client=client,
                    config=config,
                    rate_limiter=rate_limiter,
                    semaphore=semaphore,
                )
            )

        # 5. Fetch remaining pages concurrently.

        if tasks:
            remaining_results = (
                await asyncio.gather(
                    *tasks
                )
            )

            page_results.extend(
                remaining_results
            )

        # 6. Restore the original page order.

        page_results.sort(
            key=lambda result: (
                result.page_number
            )
        )

        successful_results = [
            result
            for result in page_results
            if not result.error
            and result.products
        ]

        if not successful_results:
            raise RuntimeError(
                "No page was successfully fetched."
            )

        # 7. Determine the standard page size.
        #
        # Every page except the last one is
        # expected to have the same size.
        #
        # Do not rely exclusively on page 1,
        # because it may have failed.

        full_page_sizes = [
            len(result.products)
            for result in successful_results
            if result.page_number < last_page
        ]

        if full_page_sizes:
            page_size = max(
                full_page_sizes
            )

        elif last_page == 1:
            page_size = len(
                successful_results[0].products
            )

        else:
            raise RuntimeError(
                "Cannot determine the standard "
                "page size from the available pages."
            )

        print(
            f"Detected page size: {page_size}"
        )

        # 8. Compute global product ranks.
        #
        # Preserve the original position even
        # when one or more pages have failed.

        all_products: list[dict] = []

        for result in page_results:

            if result.error:
                print(
                    f"[failed] "
                    f"page={result.page_number} "
                    f"error={result.error}"
                )

                continue

            print(
                f"[ok] "
                f"page={result.page_number} "
                f"products="
                f"{len(result.products)}"
            )

            offset = (
                (result.page_number - 1)
                * page_size
            )

            all_products.extend(
                {
                    **product,
                    "rank": offset + position,
                }
                for position, product in enumerate(
                    result.products,
                    start=1,
                )
            )

        # 9. Report crawl statistics.

        failed_pages = sum(
            1
            for result in page_results
            if result.error
        )

        print(
            f"[summary] "
            f"total_pages={last_page} "
            f"successful_pages="
            f"{len(successful_results)} "
            f"failed_pages={failed_pages} "
            f"products={len(all_products)}"
        )

        return (
            all_products,
            page_results,
        )
