"""Armco Kenya (armcokenya.com) — WooCommerce via the Store API.

Was a config-driven HTML scraper (`wc-armco-ke`) until 2026-12-26. The
HTML path broke on 2026-09-29 and stayed broken for ~20 consecutive
scheduled windows, logging the same inconclusive signature every run:
a real HTTP 200 whose body carries no `li.product` and no `woocommerce`
markup at all. CONTEXT.md §8u-§8ax record the repeated passes that
widened the diagnostic snippet without ever settling the cause.

The cause: the storefront was rebuilt on a Svelte frontend (every card
is `class="... svelte-<hash>"`), so there is no WooCommerce DOM left to
parse. WordPress and WooCommerce are still the backend — the site serves
`wp-content` assets throughout and `/wp-json/wc/store/v1/products`
answers with the full catalog (479 products, `X-WP-Total: 479`). So this
is a frontend rebuild, not a migration off WooCommerce and not a bot
block, and the Store API path sidesteps it entirely.

Category routing: 394 of the 479 products land on an existing PriceKenya
leaf. The remaining 85 are clusters this taxonomy has no leaf for —
space heaters, fans and air-conditioning, vacuum cleaners, DVD players,
TV wall brackets, and assorted small cooking appliances (rice cookers,
pressure cookers, fryers, food processors). They route to nothing and
are dropped, which is the helper's normal behaviour for unmapped
categories; revisit if those leaves ever get added.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from scrapers.common.base import RawListing
from scrapers.common.wc_store_api import fetch_wc_store_catalog

MERCHANT_META = {
    "slug": "armco-ke",
    "name": "Armco Kenya",
    "base_url": "https://armcokenya.com",
}

# Armco-specific slugs. The generic ones this catalog also needed
# (home-theaters, free-standing-cookers, toaster, water-dispensers)
# went into UNIVERSAL_CATEGORY_MAP instead, since they are not quirks.
CATEGORY_OVERRIDES = {
    # Cooker ranges, split by burner/oven fuel combination.
    "gas-electric-electric-oven": "cooking",
    "gas-burner-gas-oven": "cooking",
    "gas-burner-electric-oven": "cooking",
    "full-gas": "cooking",
    "table-top-cooker": "cooking",
    "portable-cookers": "cooking",
    # Home-entertainment audio, by channel count.
    "5-1-channel-home-theaters": "audio",
    "3-1-channel-home-theaters": "audio",
    "2-1-channel-home-theaters": "audio",
    "boom-box": "audio",
    "soundbars-and-boom-boxes-kenya": "audio",
}


async def fetch_all() -> AsyncIterator[RawListing]:
    async for r in fetch_wc_store_catalog(
        MERCHANT_META["base_url"],
        MERCHANT_META["slug"],
        override_category_map=CATEGORY_OVERRIDES,
    ):
        yield r
