from __future__ import annotations

from dataclasses import dataclass


@dataclass
class QualityCheckResult:
    name: str
    passed: bool
    message: str


def check_non_empty(
    products: list[dict],
) -> QualityCheckResult:
    count = len(products)

    return QualityCheckResult(
        name="non_empty",
        passed=count > 0,
        message=f"Product count: {count}",
    )


def check_prices(
    products: list[dict],
) -> QualityCheckResult:
    invalid = [
        product
        for product in products
        if product.get("price") is None
        or product["price"] <= 0
    ]

    return QualityCheckResult(
        name="valid_prices",
        passed=len(invalid) == 0,
        message=(
            f"Invalid prices: {len(invalid)}"
        ),
    )


def check_unique_ids(
    products: list[dict],
) -> QualityCheckResult:
    ids = [
        product["id"]
        for product in products
    ]

    duplicate_count = (
        len(ids) - len(set(ids))
    )

    return QualityCheckResult(
        name="unique_product_ids",
        passed=duplicate_count == 0,
        message=(
            f"Duplicate IDs: "
            f"{duplicate_count}"
        ),
    )


def check_ranks(
    products: list[dict],
) -> QualityCheckResult:
    """Ranks may have gaps (rejected records), never duplicates."""
    ranks = [
        product["rank"]
        for product in products
    ]

    duplicate_count = (
        len(ranks) - len(set(ranks))
    )

    return QualityCheckResult(
        name="unique_ranks",
        passed=duplicate_count == 0,
        message=(
            f"Duplicate ranks: "
            f"{duplicate_count}"
        ),
    )


def check_failed_pages(
    failed_pages: int,
    total_pages: int,
    threshold: float = 0.10,
) -> QualityCheckResult:
    """One failed page is always tolerated, more only up to the threshold."""
    allowed = max(
        1,
        int(total_pages * threshold),
    )

    return QualityCheckResult(
        name="failed_pages",
        passed=failed_pages <= allowed,
        message=(
            f"Failed pages: {failed_pages}/{total_pages}, "
            f"allowed={allowed}"
        ),
    )


def check_product_count_change(
    current_count: int,
    previous_count: int | None,
    threshold: float = 0.30,
) -> QualityCheckResult:

    if previous_count is None:
        return QualityCheckResult(
            name="product_count_change",
            passed=True,
            message=(
                "No previous successful run "
                "available"
            ),
        )

    if previous_count == 0:
        return QualityCheckResult(
            name="product_count_change",
            passed=False,
            message=(
                "Previous product count "
                "is zero"
            ),
        )

    variation = abs(
        current_count - previous_count
    ) / previous_count

    passed = variation <= threshold

    return QualityCheckResult(
        name="product_count_change",
        passed=passed,
        message=(
            f"Current={current_count}, "
            f"previous={previous_count}, "
            f"variation={variation:.2%}, "
            f"threshold={threshold:.0%}"
        ),
    )

def check_rejection_rate(
    extracted: int,
    rejected: int,
    threshold: float = 0.10,
) -> QualityCheckResult:

    if not 0 <= threshold <= 1:
        raise ValueError(
            "Rejection threshold must be between 0 and 1"
        )

    if extracted <= 0 or not 0 <= rejected <= extracted:
        return QualityCheckResult(
            name="rejection_rate",
            passed=False,
            message=(
                f"Invalid counts: extracted={extracted}, "
                f"rejected={rejected}"
            ),
        )

    rejection_rate = rejected / extracted

    return QualityCheckResult(
        name="rejection_rate",
        passed=rejection_rate <= threshold,
        message=(
            f"Rejected={rejected}/{extracted}, "
            f"rate={rejection_rate:.2%}, "
            f"threshold={threshold:.2%}"
        ),
    )

def run_quality_checks(
    products: list[dict],
    failed_pages: int = 0,
    total_pages: int = 0,
    previous_count: int | None = None,
    extracted: int | None = None,
    rejected: int = 0,
    max_rejection_rate: float = 0.10,
) -> list[QualityCheckResult]:

    results = [
        check_non_empty(products),
        check_prices(products),
        check_unique_ids(products),
        check_ranks(products),
        check_failed_pages(
            failed_pages=failed_pages,
            total_pages=total_pages,
        ),
        check_product_count_change(
            current_count=len(products),
            previous_count=previous_count,
        ),
    ]

    if extracted is not None:
        results.append(
            check_rejection_rate(
                extracted=extracted,
                rejected=rejected,
                threshold=max_rejection_rate,
            )
        )

    return results
