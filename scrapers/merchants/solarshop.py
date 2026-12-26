"""SolarShop Africa (solarshop.co.ke) — WooCommerce via the Store API.

Was a config-driven HTML scraper (`wc-solarshop-ke`) on the
`playwright-stealth` client until 2026-12-26. Every leaf had been
returning Cloudflare's `522: Connection timed out` interstitial on every
scheduled run since at least 2026-12-23 (6/6 runs checked), so the leg
yielded zero and the 41 listings on record went stale.

A 522 is Cloudflare failing to get a response from the origin, not a
block on the client — and the site serves those same category pages
fine from a residential IP. The working theory is origin load: the
category pages are ~1MB of HTML each, and the origin times out building
them for a cold cache, while Cloudflare's edge serves the warm copy to
ordinary visitors. The Store API returns the same catalog as compact
JSON, which should stay well inside the origin timeout.

That theory is unverified from a GitHub Actions IP — it can only be
confirmed by a scheduled run on this code. If 522s persist here, the
next step is the origin itself, not another client_type escalation
(`playwright-stealth` was already the strongest client available and
did not help).

Catalog: 1475 products, of which 810 route to an existing leaf —
inverters (465), solar batteries (223), solar panels (122). The rest are
charge controllers, outdoor/street/flood lights, water heaters, water
pumps, DC accessories and portable power stations, none of which have a
PriceKenya leaf. The old config entry had already decided to drop those
same categories for the same reason, so this is not a regression.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from scrapers.common.base import RawListing
from scrapers.common.wc_store_api import fetch_wc_store_catalog

MERCHANT_META = {
    "slug": "solarshop-ke",
    "name": "SolarShop Africa",
    "base_url": "https://solarshop.co.ke",
}

# This catalog splits inverters across a lot of product-family slugs;
# all of them are the `inverters` leaf. Kept merchant-local rather than
# universal because the names are specific to a solar specialist.
CATEGORY_OVERRIDES = {
    "solar-inverters": "inverters",
    "hybrid-offgrid-inverters": "inverters",
    "hybrid-ongrid-inverters": "inverters",
    "off-grid-inverters": "inverters",
    "on-grid-inverters": "inverters",
    "single-phase-inverters": "inverters",
    "three-phase-inverters": "inverters",
    "water-pumping-inverters": "inverters",
    "grid-tied-commercial-ongrid": "inverters",
    "power-backup-inverter-chargers": "inverters",
}

# 1475 products at the helper's default per_page=100 is 15 pages; the
# default max_pages=40 leaves room for the catalog to grow.


async def fetch_all() -> AsyncIterator[RawListing]:
    async for r in fetch_wc_store_catalog(
        MERCHANT_META["base_url"],
        MERCHANT_META["slug"],
        override_category_map=CATEGORY_OVERRIDES,
    ):
        yield r
