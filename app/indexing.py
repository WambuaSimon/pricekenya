"""Single source of truth for "should Google index this product page?".

This module exists because the rule used to live in two places that
silently disagreed:

  - `app/routes/meta.py` decided what went into the sitemap, counting
    **all** listings on a product.
  - `app/templates/product.html` decided whether to emit `noindex`,
    counting only the **in-stock** offers `app/routes/products.py` had
    already filtered down to.

A comment in product.html claimed the two matched. They did not, and with
47% of listings out of stock the gap was enormous: on 2026-08-22 the
sitemap advertised 2,504 product URLs of which **1,175 (46.9%) served
`noindex` when Google actually fetched them** — the site asking to be
crawled and then refusing to be indexed, ~1,200 times over. That shows up
in Search Console as "Excluded by 'noindex' tag" plus an inflated
"Discovered - currently not indexed" bucket, because every wasted fetch
comes out of the same crawl budget as the pages that do deserve indexing.

The rule is now defined once, in two forms that must stay equivalent:

  - `offers_are_indexable()` — the per-page boolean, for a product whose
    in-stock offers have already been loaded.
  - `indexable_having()` — the aggregate SQL predicate, for the bulk
    sitemap query where loading every product's offers would be absurd.

`tests/test_sitemap_indexability.py` asserts the two agree; add a case
there before changing either.

They diverged a second time, in the opposite direction, and the fix is
below. `FRESHNESS_DAYS` was applied only by the sitemap query, inlined
there rather than taken from here, so a product whose offers were all
last verified months ago was dropped from the sitemap while its page went
on serving no `robots` tag at all. Measured 2026-12-26: **1,482 of 7,317
indexable products (20%)** were in that state, pages returning 200 with a
price nobody had re-checked in 60-104 days and no sitemap entry. Verified
live on /p/vitron-90l-vdr90ss-single and /p/lg-187l-gnb202sqbb-double.

(Search-performance figures that sized the tradeoff are kept out of this
file on purpose — this repo is public, and §8 of CONTEXT.md is the standing
reason why operational detail does not get committed here.)

That is the 2026-08-22 contradiction mirrored: instead of advertising a
URL and then refusing to index it, the site declined to advertise a URL
while inviting Google to index it anyway — and the page a shopper lands
on quotes a stale price, which is worse than either. Freshness is now
part of the shared rule, in both forms, so the two cannot drift on it.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

# A product page earns indexing when it can show a shopper a real, live
# price — at least this many DISTINCT merchants with an in-stock offer.
#
# Distinct merchants rather than raw offer count: two in-stock listings from
# the same merchant is a duplicate SKU and would render as a page with two
# identical-looking rows. At a threshold of 1 the two definitions cannot
# actually diverge — any product with a live listing has a live merchant —
# so the distinct count buys nothing today. It is kept because it is the
# correct rule the moment the threshold rises again, and because the
# aggregate and per-page forms below have to stay equivalent either way.
#
# Lowered 2 -> 1 on 2026-09-09. At 2 the rule was "index only genuine
# comparisons", which sounds right and was quietly capping the site at 16%
# of its own catalog: 1,456 of 8,973 products, with 3,700 sitting at exactly
# one merchant. Those 3,700 are not thin pages — each carries a real price,
# a spec strip, freshness, a merchant link and price history. A shopper
# googling that exact model is well served by one.
#
# The tradeoff is real and this is the risk to watch: 3,700 new URLs is a
# 3.5x increase in crawl surface, and if Google judges them low-value the
# cost lands as "Crawled - currently not indexed" and wasted crawl budget on
# the pages that do rank. Watch that bucket in Search Console over the weeks
# after this ships. Reverting is a one-line change back to 2, but slow to
# take effect once Google has crawled them.
#
# NOT the same question as "can you compare prices here" — that is
# app/facets.py's MIN_MERCHANTS_TO_COMPARE, which stays at 2 and powers the
# category page's Comparable stat and the comparable-only filter. The two
# were one number until this change and several comments described them as
# one rule; they answer different questions and must not be re-linked.
MIN_DISTINCT_MERCHANTS = 1

# Products whose every listing hasn't been re-verified within this window
# are almost certainly delisted upstream — don't advertise them to Google,
# and don't let the page invite indexing either.
#
# This was sitemap-only until 2026-12-26, which is exactly how the page and
# the sitemap drifted apart again (see the module docstring). It now feeds
# both `offers_are_fresh()` and `fresh_having()`. The page still RENDERS for
# anyone holding the link — stale offers are shown with their own
# "checked <date>" stamp — it just stops asking to be indexed.
#
# Note what this does not fix: nothing in the ingest pipeline ever marks a
# listing out of stock when it stops appearing in a merchant's catalog (see
# `_reject` in scrapers/ingest.py, which only retires rows it actively
# rejects). So a delisted product keeps `in_stock=True` with a frozen
# timestamp forever, and this window is what stops that becoming an indexed
# page quoting a months-old price. A retirement sweep would address the
# cause; this addresses the symptom.
FRESHNESS_DAYS = 60


def _freshness_cutoff() -> datetime:
    return datetime.now(UTC) - timedelta(days=FRESHNESS_DAYS)


def offers_are_fresh(offers: list[dict[str, Any]]) -> bool:
    """True when at least one rendered offer was re-verified recently.

    Mirrors `fresh_having()`. A listing with no `last_checked_at` has
    never been verified and cannot make a page fresh.

    Timestamps are compared in UTC. Postgres hands back aware datetimes;
    the SQLite test fixtures can produce naive ones, so naive values are
    read as UTC rather than raising on the comparison.
    """
    cutoff = _freshness_cutoff()
    for o in offers:
        checked = o["listing"].last_checked_at
        if checked is None:
            continue
        if checked.tzinfo is None:
            checked = checked.replace(tzinfo=UTC)
        if checked >= cutoff:
            return True
    return False


def offers_are_indexable(offers: list[dict[str, Any]]) -> bool:
    """True when the rendered offer list justifies indexing the page.

    `offers` is the list built by `app/routes/products.py` — already
    filtered to in-stock listings, each entry carrying a `merchant` and a
    `listing`.
    """
    if len({o["merchant"].id for o in offers}) < MIN_DISTINCT_MERCHANTS:
        return False
    return offers_are_fresh(offers)


def fresh_having():
    """The aggregate form of `offers_are_fresh`, for a GROUP BY query.

    Same caller contract as `indexable_having()`: group by `Product.id`
    and restrict the joined rows to `Listing.in_stock IS TRUE`.
    """
    from sqlalchemy import func

    from db.models import Listing

    return func.max(Listing.last_checked_at) >= _freshness_cutoff()


def indexable_having():
    """The aggregate form of `offers_are_indexable`, for a GROUP BY query.

    Caller is responsible for the two things this clause cannot express
    on its own, and both are required for equivalence:
      - grouping by `Product.id`
      - restricting the joined rows to `Listing.in_stock IS TRUE`, so the
        distinct-merchant count only sees live offers
    """
    from sqlalchemy import func

    from db.models import Listing

    return func.count(func.distinct(Listing.merchant_id)) >= MIN_DISTINCT_MERCHANTS
