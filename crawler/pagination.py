from __future__ import annotations

from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from bs4 import BeautifulSoup


def build_page_url(
    category_url: str,
    page_number: int,
) -> str:
    parsed = urlparse(category_url)

    query = parse_qs(parsed.query)

    query["page"] = [str(page_number)]

    new_query = urlencode(
        query,
        doseq=True,
    )

    return urlunparse(
        parsed._replace(
            query=new_query
        )
    )


def detect_last_page(
    html: str,
) -> int:
    soup = BeautifulSoup(
        html,
        "lxml",
    )

    page_numbers: list[int] = []

    for link in soup.select(
        ".pagination a"
    ):
        text = link.get_text(
            strip=True
        )

        if text.isdigit():
            page_numbers.append(
                int(text)
            )

    if not page_numbers:
        return 1

    return max(page_numbers)