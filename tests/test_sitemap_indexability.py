"""The sitemap and the product page must agree on what is indexable.

They didn't, and nothing caught it. `app/routes/meta.py` counted every
Listing on a product; `product.html` counted only the in-stock offers
`app/routes/products.py` had already filtered to. A comment in the
template asserted the two matched. With 47% of listings out of stock the
gap reached 1,175 of 2,504 advertised product URLs (46.9%) — every one a
URL the sitemap asked Google to crawl and the page then refused to let it
index.

The rule now lives in app/indexing.py in two forms — a per-page boolean
and an aggregate SQL predicate. This module is the guard that they stay
equivalent: the parametrised case below builds each scenario in the DB,
renders the real product page, runs the real sitemap builder, and asserts
neither can say "index me" while the other says otherwise.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.indexing import FRESHNESS_DAYS
from db.models import Category, Listing, Merchant, Product

NOINDEX_META = '<meta name="robots" content="noindex,follow">'


@pytest.fixture
def client(session):
    from app.main import app
    from db.session import get_session

    def _override_session():
        yield session

    app.dependency_overrides[get_session] = _override_session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_session, None)


def _seed(session, offers: list[tuple[int, bool]], checked_days_ago: int = 0) -> str:
    """Create one product with `offers` as (merchant_id, in_stock) pairs.

    Returns the product slug. Product carries an image_url, so the
    sitemap's image filter never confounds the result.

    `checked_days_ago` ages every listing's `last_checked_at`. It defaults
    to 0 (fresh) so the merchant-count cases below stay unaffected; the
    freshness cases pass it explicitly.
    """
    session.add(Category(id=1, slug="phones", name="Phones",
                         parent_id=None, sort_order=1))
    for mid in {m for m, _ in offers}:
        session.add(Merchant(id=mid, slug=f"m{mid}", name=f"Merchant {mid}",
                             base_url=f"https://m{mid}.example"))
    product = Product(
        slug="test-product",
        canonical_key="brand|model",
        brand="samsung",
        model="model",
        title="Samsung Test Product",
        category_slug="phones",
        image_url="https://example.com/img.jpg",
    )
    session.add(product)
    session.commit()
    session.refresh(product)

    for i, (merchant_id, in_stock) in enumerate(offers):
        session.add(
            Listing(
                product_id=product.id,
                merchant_id=merchant_id,
                url=f"https://m{merchant_id}.example/p/{i}",
                title_on_merchant="Samsung Test Product",
                price_kes=Decimal("10000"),
                in_stock=in_stock,
                last_checked_at=datetime.now(UTC) - timedelta(days=checked_days_ago),
            )
        )
    session.commit()
    return product.slug


def _sitemap_has(session, slug: str) -> bool:
    from app.routes.meta import _build_sitemap_xml

    body, _ = _build_sitemap_xml(session)
    return f"/p/{slug}<" in body or f"/p/{slug}</loc>" in body


@pytest.mark.parametrize(
    "offers,expected_indexable,why",
    [
        ([(1, True), (2, True)], True,
         "two merchants, both live — a real comparison"),
        ([(1, True)], True,
         "one live merchant. Indexable since 2026-09-09: the page still "
         "shows a real price, specs, freshness and a merchant link, which "
         "is what someone googling this exact model wants. Was False while "
         "MIN_DISTINCT_MERCHANTS was 2"),
        ([], False,
         "no offers at all — a dead page. The floor is a LIVE offer, not "
         "a listing, and lowering the threshold to 1 must not lower it to 0"),
        ([(1, False), (2, False)], False,
         "two merchants but both sold out: the page renders no offers. "
         "This is the exact case the old sitemap query got wrong — it "
         "counted the listings and advertised the URL anyway. Unaffected "
         "by the 2026-09-09 change, and the reason that change is safe"),
        ([(1, True), (2, False)], True,
         "one live merchant once the sold-out one is dropped — indexable "
         "on the same grounds as the single-offer case above"),
        ([(1, True), (1, True)], True,
         "two live listings from ONE merchant. Indexable at a threshold of "
         "1, but note this is the case that stops discriminating: distinct-"
         "merchant and raw-listing counting only diverge above 1. The "
         "distinct count is kept because it is the correct rule if the "
         "threshold ever rises again"),
    ],
)
def test_sitemap_and_page_agree(session, client, offers, expected_indexable, why):
    slug = _seed(session, offers)

    resp = client.get(f"/p/{slug}")
    assert resp.status_code == 200
    page_says_indexable = NOINDEX_META not in resp.text

    assert page_says_indexable is expected_indexable, why
    assert _sitemap_has(session, slug) is expected_indexable, why
    assert page_says_indexable is _sitemap_has(session, slug), (
        "sitemap and product page disagree — this is the 2026-08-22 bug"
    )


def test_empty_categories_are_not_advertised(session):
    """A category with no products anywhere in its subtree is noindex when
    rendered (categories.py: `total_rows == 0`), so it must not be in the
    sitemap either. Seven of 46 were, before this."""
    from app.routes.meta import _build_sitemap_xml

    session.add(Category(id=1, slug="electronics", name="Electronics",
                         parent_id=None, sort_order=1))
    session.add(Category(id=2, slug="phones", name="Phones",
                         parent_id=1, sort_order=2))
    session.add(Category(id=3, slug="toilets", name="Toilets",
                         parent_id=None, sort_order=3))
    session.add(Merchant(id=1, slug="m1", name="M1",
                         base_url="https://m1.example"))
    phone = Product(
        slug="a-phone", canonical_key="b|m", brand="b", model="m",
        title="A Phone", category_slug="phones",
        image_url="https://example.com/i.jpg",
    )
    session.add(phone)
    session.commit()
    session.refresh(phone)
    # The product needs a LIVE listing to make its category non-empty. Since
    # 2026-08-25 "non-empty" means "has something buyable", matching what the
    # category page renders — a category whose stock is all sold out shows
    # zero rows and goes noindex, so advertising it would recreate the
    # advertise-then-refuse contradiction from #22.
    session.add(Listing(
        product_id=phone.id, merchant_id=1, url="https://m1.example/p",
        title_on_merchant="A Phone", price_kes=Decimal("10000"),
        in_stock=True,
        last_checked_at=datetime.now(UTC),
    ))
    session.commit()

    body, _ = _build_sitemap_xml(session)

    assert "/c/phones<" in body or "/c/phones</loc>" in body
    # Structural parent of a category that HAS products stays in — its
    # landing page aggregates the subtree.
    assert "/c/electronics<" in body or "/c/electronics</loc>" in body
    assert "/c/toilets" not in body, "empty category advertised to Google"


@pytest.mark.parametrize(
    "checked_days_ago,expected_indexable,why",
    [
        (0, True, "checked today — plainly fresh"),
        (FRESHNESS_DAYS - 5, True,
         "inside the window. Picked relative to the constant so raising "
         "FRESHNESS_DAYS doesn't silently turn this case into a no-op"),
        (FRESHNESS_DAYS + 5, False,
         "past the window. THIS is the 2026-12-26 bug: the sitemap query "
         "applied FRESHNESS_DAYS and dropped the URL, while the page "
         "applied only the merchant count and served no robots tag, so "
         "Google was invited to index a page quoting a price nobody had "
         "re-checked in two months. 1,482 of 7,317 indexable products "
         "were in that state"),
        (365, False, "a year stale — delisted upstream in all likelihood"),
    ],
)
def test_sitemap_and_page_agree_on_freshness(
    session, client, checked_days_ago, expected_indexable, why
):
    """Freshness is part of the shared rule, not a sitemap-only filter.

    Same contract as test_sitemap_and_page_agree: neither form may say
    "index me" while the other says otherwise. A live single-merchant
    offer is used throughout, so the merchant count is never what decides
    these cases — only the age is.
    """
    slug = _seed(session, [(1, True)], checked_days_ago=checked_days_ago)

    resp = client.get(f"/p/{slug}")
    assert resp.status_code == 200, "stale pages must still RENDER, just not invite indexing"
    page_says_indexable = NOINDEX_META not in resp.text

    assert page_says_indexable is expected_indexable, why
    assert _sitemap_has(session, slug) is expected_indexable, why
    assert page_says_indexable is _sitemap_has(session, slug), (
        "sitemap and product page disagree on freshness — the 2026-12-26 bug"
    )


def test_offers_are_fresh_tolerates_naive_and_missing_timestamps(session):
    """Postgres returns aware datetimes, the SQLite fixtures can return
    naive ones, and a never-scraped listing has None. None of the three may
    raise on the comparison."""
    from types import SimpleNamespace

    from app.indexing import offers_are_fresh

    def offer(ts):
        return {"merchant": SimpleNamespace(id=1), "listing": SimpleNamespace(last_checked_at=ts)}

    assert offers_are_fresh([offer(datetime.now(UTC))]) is True
    assert offers_are_fresh([offer(datetime.now())]) is True, "naive == UTC, not an error"
    assert offers_are_fresh([offer(None)]) is False, "never verified is not fresh"
    assert offers_are_fresh([]) is False
    assert offers_are_fresh(
        [offer(None), offer(datetime.now(UTC))]
    ) is True, "one fresh offer is enough"
