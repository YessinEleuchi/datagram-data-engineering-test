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
    ranks = sorted(
        product["rank"]
        for product in products
    )

    expected = list(
        range(1, len(products) + 1)
    )

    passed = ranks == expected

    return QualityCheckResult(
        name="continuous_ranks",
        passed=passed,
        message=(
            "Ranks are continuous"
            if passed
            else "Ranks are not continuous"
        ),
    )


def check_failed_pages(
    failed_pages: int,
) -> QualityCheckResult:
    return QualityCheckResult(
        name="no_failed_pages",
        passed=failed_pages == 0,
        message=(
            f"Failed pages: "
            f"{failed_pages}"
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


def run_quality_checks(
    products: list[dict],
    failed_pages: int,
    previous_count: int | None = None,
) -> list[QualityCheckResult]:

    return [
        check_non_empty(products),
        check_prices(products),
        check_unique_ids(products),
        check_ranks(products),
        check_failed_pages(
            failed_pages
        ),
        check_product_count_change(
            current_count=len(products),
            previous_count=previous_count,
        ),
    ]