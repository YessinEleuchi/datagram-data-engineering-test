import asyncio
from datetime import datetime

import httpx

from crawler import crawler
from crawler.config import CrawlerConfig
from crawler.parser import parse_price, parse_products
from crawler.quality import run_quality_checks
from crawler.run import validate_products


URL = "https://shop.test/1-category"


def card(product_id, price="1 299,000 DT", link=True):
    title = f'<a href="/{product_id}.html">P{product_id}</a>' if link else ""

    return f"""
    <article class="product-miniature" data-id-product="{product_id}">
        <h2 class="product-title">{title}</h2>
        <a class="product-thumbnail"><img data-src="/{product_id}.jpg"></a>
        <div class="product-manufacturer">
            <img class="manufacturer-logo" alt="HP">
        </div>
        <div class="product-price-and-shipping">
            <span class="price">{price}</span>
        </div>
    </article>
    """


def crawl(monkeypatch, handler):
    client = httpx.AsyncClient

    def mock_client(**kwargs):
        kwargs.pop("limits")
        return client(transport=httpx.MockTransport(handler), **kwargs)

    async def no_sleep(_):
        pass

    monkeypatch.setattr(crawler.httpx, "AsyncClient", mock_client)
    monkeypatch.setattr(crawler.asyncio, "sleep", no_sleep)

    config = CrawlerConfig(URL, 5, 1000, 5, 3)

    return asyncio.run(crawler.crawl_category(config))


def test_parse_price():
    assert parse_price("1 299,000 DT") == 1299.0
    assert parse_price("1\xa0049,555 DT") == 1049.56
    assert parse_price("") is None


def test_urls_are_absolute():
    product = parse_products(card(7), URL)[0]

    assert product["productUrl"] == "https://shop.test/7.html"
    assert product["imageUrl"] == "https://shop.test/7.jpg"


def test_retries_and_failed_page(monkeypatch):
    calls = {}

    def handler(request):
        page = int(request.url.params.get("page", 1))
        calls[page] = calls.get(page, 0) + 1

        if page == 2:
            return httpx.Response(500)

        if page == 3 and calls[page] == 1:
            return httpx.Response(429)

        links = "".join(f"<a>{n}</a>" for n in (1, 2, 3))

        return httpx.Response(
            200,
            text=card(page * 10)
            + card(page * 10 + 1)
            + f'<div class="pagination">{links}</div>',
        )

    products, pages = crawl(monkeypatch, handler)

    assert calls == {1: 1, 2: 3, 3: 2}
    assert [page.page_number for page in pages if page.error] == [2]

    # Page 2 is missing but the ranks of page 3 are still exact.
    assert [p["rank"] for p in products] == [1, 2, 5, 6]


def test_invalid_and_duplicate_records_are_rejected():
    html = card(1) + card(2, link=False) + card(3, price="0 DT") + card(1)

    raw = [
        {**product, "rank": rank}
        for rank, product in enumerate(parse_products(html, URL), start=1)
    ]

    valid, rejects = validate_products(raw, datetime(2026, 1, 1))

    assert [product["id"] for product in valid] == [1]
    assert valid[0]["created"] == "2026-01-01 00:00:00"
    assert [reject["record"]["rank"] for reject in rejects] == [2, 3, 4]
    assert all(reject["reason"] for reject in rejects)


def failed_checks(count, **kwargs):
    # Rank 3 is missing, as if the record had been rejected.
    products = [
        {"id": n, "rank": n, "price": 10.0}
        for n in range(1, count + 1)
        if n != 3
    ]

    return [
        result.name
        for result in run_quality_checks(products, **kwargs)
        if not result.passed
    ]


def test_quality_checks():
    assert failed_checks(100, failed_pages=1, total_pages=5) == []
    assert failed_checks(100, failed_pages=2, total_pages=5) == ["failed_pages"]
    assert failed_checks(100, previous_count=200) == ["product_count_change"]
    assert failed_checks(0) == ["non_empty"]
