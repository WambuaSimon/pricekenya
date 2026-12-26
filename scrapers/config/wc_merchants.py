"""Config for the WooCommerce-batch scraper.

Each entry is a merchant we auto-discovered as running a standard WooCommerce
theme with product-category URLs exposed in the site nav. Category URLs were
enumerated from each merchant's homepage on 2026-07-07 and mapped to
PriceKenya taxonomy leaves via slug keyword matching. When a merchant
customises their category slugs later, refresh this file with a re-discovery
pass rather than editing entries individually.

The batch scraper (scrapers/merchants/wc_batch.py) reads this dict and runs
each merchant sequentially through the shared fetch_woocommerce_category
helper — no per-merchant module needed.
"""

from __future__ import annotations

# merchant_slug → { meta: {...}, leaf_to_urls: { leaf: [url, ...] } }
WC_MERCHANTS: dict[str, dict] = {
    "fivestar-ke": {
        "meta": {"slug": "fivestar-ke", "name": "Fivestar Electronics", "base_url": "https://fivestar.co.ke"},
        "leaf_to_urls": {
            "audio": ["https://fivestar.co.ke/product-category/accessories/headphones"],
            "blenders": ["https://fivestar.co.ke/product-category/kitchen-electronics/blender"],
            "cameras": ["https://fivestar.co.ke/product-category/cameras", "https://fivestar.co.ke/product-category/cameras/xiaomi-cameras"],
            "cooking": ["https://fivestar.co.ke/product-category/kitchen-electronics/cooker", "https://fivestar.co.ke/product-category/kitchen-electronics/microwaves"],
            "laptops": ["https://fivestar.co.ke/product-category/laptops", "https://fivestar.co.ke/product-category/laptops/lenovo-laptops"],
            "phone-tablet-accessories": ["https://fivestar.co.ke/product-category/accessories"],
            "phones": ["https://fivestar.co.ke/product-category/smartphones", "https://fivestar.co.ke/product-category/smartphones/mobile-phones"],
            "refrigerators": ["https://fivestar.co.ke/product-category/kitchen-electronics/chest-freezers", "https://fivestar.co.ke/product-category/kitchen-electronics/fridge", "https://fivestar.co.ke/product-category/kitchen-electronics/showcase-fridges"],
            "tablets": ["https://fivestar.co.ke/product-category/smartphones/kids-tablets", "https://fivestar.co.ke/product-category/smartphones/tablet"],
            "tvs": ["https://fivestar.co.ke/product-category/accessories/tv", "https://fivestar.co.ke/product-category/smart-tvs", "https://fivestar.co.ke/product-category/smart-tvs/samsung-smart-tvs"],
            "washers-dryers": ["https://fivestar.co.ke/product-category/dryers", "https://fivestar.co.ke/product-category/dryers/hisense-dryers", "https://fivestar.co.ke/product-category/dryers/samsung-dryers"],
        },
    },
    "le-ke": {
        "meta": {"slug": "le-ke", "name": "LE Kenya", "base_url": "https://le.co.ke"},
        "leaf_to_urls": {
            "audio": ["https://le.co.ke/product-category/earphones-and-headphones"],
            "cooking": ["https://le.co.ke/product-category/home-appliances/cookers"],
            "laptops": ["https://le.co.ke/product-category/computers-laptops"],
            "phone-tablet-accessories": ["https://le.co.ke/product-category/cameras-accessories", "https://le.co.ke/product-category/electronic-accessories", "https://le.co.ke/product-category/electronic-accessories/accessories"],
            "refrigerators": ["https://le.co.ke/product-category/fridges-freezers"],
            "tablets": ["https://le.co.ke/product-category/phones-tablets"],
            "tvs": ["https://le.co.ke/product-category/smart-digital-tvs"],
        },
    },
    # finetech-ke deprecated 2026-08-21 — the merchant is gone, not blocked:
    # finetech.co.ke is NXDOMAIN at both 8.8.8.8 and 1.1.1.1 (the domain
    # lapsed; finetech.ke is an unrelated parked host on Namecheap shared
    # hosting). CI printed `[wc-store] finetech-ke page1 GET failed:
    # RetryError[...DNSError]` on every run since ~2026-08-05 but the leg
    # still exited 0 — see MIN_PRIOR_LISTINGS_FOR_CHECK in scrapers/ingest.py.
    # Only 12 listings; catalog (Infinix/Tecno/Oppo phones + HP/Lenovo
    # laptops) is fully covered by Jumia / Kilimall / Phone Place / Avechi.
    # scrapers/merchants/finetech.py deleted along with this entry.
    "dixons-ke": {
        "meta": {"slug": "dixons-ke", "name": "Dixons", "base_url": "https://www.dixons.co.ke"},
        "leaf_to_urls": {
            "audio": ["https://www.dixons.co.ke/product-category/mobiles/earphones-headphones"],
            "cameras": ["https://www.dixons.co.ke/product-category/cameras", "https://www.dixons.co.ke/product-category/cameras/digital-cameras", "https://www.dixons.co.ke/product-category/cameras/professional-cameras"],
            "cooking": ["https://www.dixons.co.ke/product-category/cookers-ovens/free-standing-cookers", "https://www.dixons.co.ke/product-category/cookers-ovens/microwave-ovens", "https://www.dixons.co.ke/product-category/cookers-ovens/ovens"],
            "laptops": ["https://www.dixons.co.ke/product-category/computing/laptops"],
            "phone-tablet-accessories": ["https://www.dixons.co.ke/product-category/electronics/accessories", "https://www.dixons.co.ke/product-category/fridges-freezers/accessories-fridges-freezers", "https://www.dixons.co.ke/product-category/kitchen-appliances/accessories-kitchen-appliances"],
            "phones": ["https://www.dixons.co.ke/product-category/mobiles/feature-phones", "https://www.dixons.co.ke/product-category/mobiles/smart-phones"],
            "refrigerators": ["https://www.dixons.co.ke/product-category/fridges-freezers", "https://www.dixons.co.ke/product-category/fridges-freezers/freezers", "https://www.dixons.co.ke/product-category/fridges-freezers/fridges"],
            "tablets": ["https://www.dixons.co.ke/product-category/mobiles/tablets"],
            "tvs": ["https://www.dixons.co.ke/product-category/electronics/televisions"],
            "washers-dryers": ["https://www.dixons.co.ke/product-category/washers-dryers/dishwasher", "https://www.dixons.co.ke/product-category/washers-dryers/dryers", "https://www.dixons.co.ke/product-category/washers-dryers/washing-machines"],
        },
    },
    # techonline-ke removed 2026-08-04: site owner turned on a strict
    # Cloudflare Managed Challenge that blocks every category / product /
    # sitemap / wp-json path with the "Just a moment..." interstitial.
    # Plain httpx, curl_cffi (chrome/safari/firefox/edge impersonation),
    # and Playwright (headless AND headed real Chrome + stealth patches)
    # all fail the challenge — a 30s+ wait never clears it. GitHub
    # Actions runners will fare worse. Residential-proxy Playwright
    # would be needed to bring the merchant back; not worth the cost for
    # a mostly-appliance catalog already covered by Hotpoint / Fivestar
    # / Dixons / Ramtons.
    "jojabo-ke": {
        "meta": {"slug": "jojabo-ke", "name": "Jojabo Technologies", "base_url": "https://jojabotechnologies.co.ke"},
        # TLS-fingerprint block on GHA IPs since 2026-10-27 was fixed with
        # `client_type: "cffi"` (#104). That stopped holding on 2026-11-01:
        # every leaf now logs a bare `RetryError[HTTPError]` (curl_cffi's own
        # exception for a real error status returned *despite* Chrome TLS
        # impersonation — not httpx's `HTTPStatusError`, so cffi is still
        # getting a response, and not a Timeout, so it's not a network-layer
        # drop). Confirmed identical across 2026-11-01 through 2026-11-04
        # (4/4 scheduled runs). This is the same escalation signature
        # solarshop-ke/smartdevices-ke/eamobitech-ke/audiocom-ke each hit on
        # cffi before needing `playwright-stealth`, and in none of those
        # cases did the signature resolve on its own.
        "client_type": "playwright-stealth",
        "leaf_to_urls": {
            "audio": ["https://jojabotechnologies.co.ke/product-category/audio-mixer", "https://jojabotechnologies.co.ke/product-category/bass-speakers", "https://jojabotechnologies.co.ke/product-category/earbuds"],
            "cameras": ["https://jojabotechnologies.co.ke/product-category/camera", "https://jojabotechnologies.co.ke/product-category/cctv-cameras"],
            "console-accessories": ["https://jojabotechnologies.co.ke/product-category/acoustics-gaming-headsets", "https://jojabotechnologies.co.ke/product-category/gaming-headsets"],
            "laptops": ["https://jojabotechnologies.co.ke/product-category/computer-accessories", "https://jojabotechnologies.co.ke/product-category/computer-accessories-laptops", "https://jojabotechnologies.co.ke/product-category/gaming-laptops"],
            "peripherals-accessories": ["https://jojabotechnologies.co.ke/product-category/gaming-keyboards", "https://jojabotechnologies.co.ke/product-category/keyboards", "https://jojabotechnologies.co.ke/product-category/mouse"],
            "phone-tablet-accessories": ["https://jojabotechnologies.co.ke/product-category/phone-accessories"],
            "phones": ["https://jojabotechnologies.co.ke/product-category/phones"],
            "tablets": ["https://jojabotechnologies.co.ke/product-category/deal-of-the-week-hot-sale-tablets", "https://jojabotechnologies.co.ke/product-category/ipad", "https://jojabotechnologies.co.ke/product-category/ipad-tablets"],
            "tvs": ["https://jojabotechnologies.co.ke/product-category/gaming-tv-sound-systems", "https://jojabotechnologies.co.ke/product-category/tv-sound-systems"],
        },
    },
    # tclke-ke deprecated 2026-09-06: the site was rebuilt on base44, a
    # JS app platform. tclke.co.ke now serves a 4.4KB SPA shell on every
    # path and renders to 7.8KB with zero product nodes under Playwright —
    # no li.product, no .product, no /product/ links, no "woocommerce"
    # anywhere in the DOM. This is not a block: curl_cffi already returns
    # 200. The WooCommerce fetcher simply has nothing to parse, so the leg
    # went to zero cards rather than erroring, which is why it sat stale
    # for 76h without tripping ScraperYieldTooLow (that guard needs a leg
    # to RUN and yield zero; this one ran and yielded zero, but the
    # per-category caller opts out of the check).
    #
    # Recovering the 88 listings means a base44-specific fetcher against
    # whatever JSON API the app calls — a new scraper, not a config tweak.
    # Deprecated until that is worth building.
    "megatech-ke": {
        "meta": {"slug": "megatech-ke", "name": "Megatech Electronics", "base_url": "https://megatechelectronics.co.ke"},
        # Category pages 200 fine from residential IPs. Bot posture has
        # escalated in stages:
        #   - 2026-08-04: plain httpx got a stripped shell → moved to cffi
        #   - 2026-08-11: cffi now gets a JS-refresh challenge shell too
        #     (setTimeout(...window.location.reload...)). Only Playwright
        #     with stealth can execute the JS and land on the real page.
        #     Same escalation seen for housewife-ke, and same fix as
        #     patabay-ke / wc-hisense-kenya-ke.
        #
        # 2026-08-04 catalog audit: /smartphones has 16 pages of SKUs;
        # the shared fetcher caps at 3, so each per-brand feed (samsung,
        # tecno, oppo…) is enumerated separately to reach the full ~300
        # phone catalog. /laptops was entirely missing (57+ SKUs). Empty
        # categories were excluded.
        "client_type": "playwright-stealth",
        "leaf_to_urls": {
            "audio": [
                "https://megatechelectronics.co.ke/product-category/audio",
                "https://megatechelectronics.co.ke/product-category/audio/earbuds-audio",
                "https://megatechelectronics.co.ke/product-category/audio/earphones",
                "https://megatechelectronics.co.ke/product-category/audio/headphones",
            ],
            "phone-tablet-accessories": [
                "https://megatechelectronics.co.ke/product-category/accessories",
                "https://megatechelectronics.co.ke/product-category/accessories/chargers",
            ],
            "phones": [
                "https://megatechelectronics.co.ke/product-category/smartphones",
                "https://megatechelectronics.co.ke/product-category/smartphones/iphone",
                "https://megatechelectronics.co.ke/product-category/smartphones/samsung",
                "https://megatechelectronics.co.ke/product-category/smartphones/tecno",
                "https://megatechelectronics.co.ke/product-category/smartphones/oppo",
                "https://megatechelectronics.co.ke/product-category/smartphones/vivo",
                "https://megatechelectronics.co.ke/product-category/smartphones/infinix",
                "https://megatechelectronics.co.ke/product-category/smartphones/itel",
                "https://megatechelectronics.co.ke/product-category/smartphones/redmi",
                "https://megatechelectronics.co.ke/product-category/smartphones/realme",
                "https://megatechelectronics.co.ke/product-category/smartphones/one-plus",
                "https://megatechelectronics.co.ke/product-category/smartphones/google-pixel",
                "https://megatechelectronics.co.ke/product-category/smartphones/nothing-phone",
                "https://megatechelectronics.co.ke/product-category/smartphones/honor-phones",
            ],
            "laptops": [
                "https://megatechelectronics.co.ke/product-category/laptops",
                "https://megatechelectronics.co.ke/product-category/laptops/hp-laptops",
                "https://megatechelectronics.co.ke/product-category/laptops/lenovo-laptops",
                "https://megatechelectronics.co.ke/product-category/laptops/dell-laptops",
            ],
            "tablets": [
                "https://megatechelectronics.co.ke/product-category/tablets",
                "https://megatechelectronics.co.ke/product-category/tablets/infinix-tablet",
                "https://megatechelectronics.co.ke/product-category/tablets/oppo-tablets",
                "https://megatechelectronics.co.ke/product-category/tablets/samsung-tablets",
            ],
        },
    },
    "zurimall-ke": {
        "meta": {"slug": "zurimall-ke", "name": "Zurimall", "base_url": "https://zurimall.co.ke"},
        "leaf_to_urls": {
            "audio": ["https://zurimall.co.ke/product-category/tvs-hometheaters/soundbars"],
            "cameras": ["https://zurimall.co.ke/product-category/accessories/cameras", "https://zurimall.co.ke/product-category/accessories/cctv-cameras"],
            "laptops": ["https://zurimall.co.ke/product-category/all-laptops", "https://zurimall.co.ke/product-category/all-laptops-filters", "https://zurimall.co.ke/product-category/all-laptops-prices-filter", "https://zurimall.co.ke/product-category/accessories/gaming"],
            "phone-tablet-accessories": ["https://zurimall.co.ke/product-category/accessories", "https://zurimall.co.ke/product-category/accessories/networking-cables"],
            "phones": ["https://zurimall.co.ke/product-category/iphones", "https://zurimall.co.ke/product-category/phones", "https://zurimall.co.ke/product-category/phones/iphone"],
            "tvs": ["https://zurimall.co.ke/product-category/tvs-hometheaters", "https://zurimall.co.ke/product-category/tvs-hometheaters/hisense-tvs", "https://zurimall.co.ke/product-category/tvs-hometheaters/lg-tvs"],
        },
    },
    "quest-ke": {
        "meta": {"slug": "quest-ke", "name": "Quest Appliances", "base_url": "https://www.questappliances.com"},
        "leaf_to_urls": {
            "audio": ["https://www.questappliances.com/product-category/televisions-audio/portable-speakers", "https://www.questappliances.com/product-category/televisions-audio/speakers-sound-systems"],
            "blenders": ["https://www.questappliances.com/product-category/home-appliances/blenders-juicers"],
            "cooking": ["https://www.questappliances.com/product-category/home-appliances/microwaves", "https://www.questappliances.com/product-category/home-appliances/pressure-cooker", "https://www.questappliances.com/product-category/home-appliances/standing-cookers"],
            "ironing-laundry": ["https://www.questappliances.com/product-category/home-appliances/garment-steamer", "https://www.questappliances.com/product-category/home-appliances/irons"],
            "kettles": ["https://www.questappliances.com/product-category/home-appliances/kettles"],
            "phone-tablet-accessories": ["https://www.questappliances.com/product-category/accessories", "https://www.questappliances.com/product-category/accessories/cables", "https://www.questappliances.com/product-category/personal-care/hair-accessories"],
            "phones": ["https://www.questappliances.com/product-category/smartphone"],
            "refrigerators": ["https://www.questappliances.com/product-category/home-appliances/refrigerators-freezers"],
            "tablets": ["https://www.questappliances.com/product-category/home-appliances/tabletop-cookers"],
            "toasters": ["https://www.questappliances.com/product-category/home-appliances/toasters-sandwich-makers"],
            "tvs": ["https://www.questappliances.com/product-category/televisions-audio", "https://www.questappliances.com/product-category/televisions-audio/cameras-televisions-audio", "https://www.questappliances.com/product-category/televisions-audio/digital-tvs"],
            "washers-dryers": ["https://www.questappliances.com/product-category/home-appliances/washing-machine"],
        },
    },
    # smartdevices-ke deprecated 2026-09-15: escalated past playwright-stealth,
    # the top of this codebase's client_type ladder (grep `client_type ==` in
    # scrapers/common/*.py — nothing stronger exists). §8n flipped it cffi ->
    # playwright-stealth (#42) on 2026-09-07 after cffi started getting
    # curl_cffi's own RetryError[HTTPError]; §8o found playwright-stealth
    # never actually held — every leaf across runs 34377874909/34438111965/
    # 34501761493 logged Cloudflare-issued `page1 zero cards (status 522 or
    # 523, body head): '<html><head></head><body></body></html>'`, i.e. a
    # real navigation response with Cloudflare itself reporting the origin
    # server unreachable, not a challenge page. This pass (runs 34738650798 ->
    # 34878569812, 2026-09-13 -> 2026-09-14) confirms it: still 522/523 on
    # every leaf in all 4 scheduled runs checked, and there has not been a
    # single green run on any client_type since #42 landed on 2026-09-07 —
    # 8 consecutive scheduled runs, over a week, with no recovery. That
    # matches exactly the "if it's still failing next pass with no green run
    # in between" bar §8o set for calling this a merchant-hosting failure
    # rather than a transient origin outage. No client-side change can route
    # around an origin Cloudflare itself can't reach. 137 listings on record;
    # catalog (phones/laptops/TVs/audio/appliances/solar) is fully covered by
    # Jumia / Kilimall / Hotpoint / Phone Place / solar specialists.
    "smartphoneskenya-ke": {
        "meta": {"slug": "smartphoneskenya-ke", "name": "Smartphones Kenya", "base_url": "https://smartphoneskenya.co.ke"},
        # Category pages return healthy HTML (133 products) from residential
        # IPs on plain httpx, but every cron since 2026-08-03 yielded ZERO
        # from GitHub Actions IPs — identical failure mode to megatech-ke
        # on 2026-07-19 (see the "megatech-ke: switch to cffi client" fix).
        # Chrome TLS impersonation via curl_cffi unblocked the CI runner IPs
        # from 2026-08-04.
        #
        # 2026-12-23: escalated past cffi. Every leaf's page 1 now logs the
        # JS-refresh bot-mitigation stub (`setTimeout(function(){window.
        # location.reload();}, 5000)` in a <20KB document) in the two most
        # recent scheduled runs — the same signature housewife-ke and
        # megatech-ke hit before they needed playwright-stealth. cffi's
        # Chrome TLS impersonation no longer clears it; a real headless
        # browser is needed to let the challenge resolve.
        "client_type": "playwright-stealth",
        "leaf_to_urls": {
            "audio": ["https://smartphoneskenya.co.ke/product-category/soundbar"],
            "laptops": ["https://smartphoneskenya.co.ke/product-category/computers", "https://smartphoneskenya.co.ke/product-category/computers/laptops"],
            "phone-tablet-accessories": ["https://smartphoneskenya.co.ke/product-category/phones-in-kenya/accessories-phones-in-kenya"],
            "phones": ["https://smartphoneskenya.co.ke/product-category/phones-in-kenya", "https://smartphoneskenya.co.ke/product-category/phones-in-kenya/infinix-phones", "https://smartphoneskenya.co.ke/product-category/phones-in-kenya/iphones"],
            "tablets": ["https://smartphoneskenya.co.ke/product-category/tablets-in-kenya/kids-tablets"],
            "tvs": ["https://smartphoneskenya.co.ke/product-category/televisions"],
        },
    },
    # patabay-ke removed: their custom WC theme hides prices from category
    # cards entirely — the price only renders on the product detail page.
    # The shared fetch_woocommerce_category helper works off the card, so
    # every listing dropped for lack of a .price element. Bringing this
    # merchant online would need a per-product-page fetcher (Hotpoint style).
    # zuka-ke deprecated 2026-08-11: LiteSpeed firewall now silently drops
    # GitHub Actions Azure IPs at the network layer — every category fetch
    # exits as RetryError[Future ... raised Timeout] with no HTTP response,
    # even via curl_cffi's Chrome TLS impersonation (the 2026-08-04 fix).
    # From CI's POV the site is unreachable; residential-proxy Playwright
    # is the only path back and isn't cost-justified for a 42-listing
    # mid-tier catalog whose categories are deeply covered by Hotpoint /
    # Fivestar / Housewife's Paradise / Kilimall / Jumia. URLs still return
    # 200 with intact WC product cards from residential IPs, so the entry
    # is drop-not-restructure — restore verbatim if the block ever lifts.
    # techstore-ke moved to scrapers/merchants/techstore.py (WC Store API path).
    "devicestech-ke": {
        "meta": {"slug": "devicestech-ke", "name": "Devices Technology Store", "base_url": "https://www.devicestech.co.ke"},
        "leaf_to_urls": {
            "audio": ["https://www.devicestech.co.ke/product-category/computer-accessories/audio-speakers", "https://www.devicestech.co.ke/product-category/computer-accessories/earphones", "https://www.devicestech.co.ke/product-category/computer-accessories/headphones"],
            "cameras": ["https://www.devicestech.co.ke/product-category/cctv-cameras/hd-cameras", "https://www.devicestech.co.ke/product-category/cctv-cameras/ip-cameras"],
            "laptops": ["https://www.devicestech.co.ke/product-category/computer-accessories/docking-stations-computer-accessories"],
            "peripherals-accessories": ["https://www.devicestech.co.ke/product-category/computer-accessories/keyboards", "https://www.devicestech.co.ke/product-category/computer-accessories/mouse", "https://www.devicestech.co.ke/product-category/computer-accessories/usb-hub"],
            "phone-tablet-accessories": ["https://www.devicestech.co.ke/product-category/computer-accessories/cables", "https://www.devicestech.co.ke/product-category/computer-accessories/laptop-chargers"],
            "tablets": ["https://www.devicestech.co.ke/product-category/tablets"],
            "tvs": ["https://www.devicestech.co.ke/product-category/tvs"],
        },
    },
    "nairobilaptops-ke": {
        "meta": {"slug": "nairobilaptops-ke", "name": "Nairobi Laptops", "base_url": "https://nairobilaptops.co.ke"},
        # Yields 106 locally via plain httpx but zero from GitHub Actions
        # IPs (2026-07-20 cron). Chrome TLS impersonation unblocks it,
        # same tactic as megatech / ramtons / brandcart / phoneshop.
        "client_type": "cffi",
        "leaf_to_urls": {
            "audio": ["https://nairobilaptops.co.ke/product-category/soundbars"],
            "cameras": ["https://nairobilaptops.co.ke/product-category/camera", "https://nairobilaptops.co.ke/product-category/cctv"],
            "laptops": ["https://nairobilaptops.co.ke/product-category/desktops", "https://nairobilaptops.co.ke/product-category/laptops"],
            "phones": ["https://nairobilaptops.co.ke/product-category/phones"],
            "tvs": ["https://nairobilaptops.co.ke/product-category/televisions"],
        },
    },
    "solarshop-ke": {
        "meta": {"slug": "solarshop-ke", "name": "SolarShop Africa", "base_url": "https://solarshop.co.ke"},
        # Solar-focused specialist. Dropping /solar-charge-controllers/ URLs
        # (my keyword discovery routed them to console-accessories because
        # "controller" is in the leaf keyword — that's for PS5/Xbox pads,
        # not power electronics; no matcher covers charge controllers yet).
        # Also dropping /solar-dc-cables-accessories/ and outdoor-lights.
        #
        # Every leaf started failing 2026-09-03 with RetryError[HTTPStatusError]
        # (and one ConnectError) on plain httpx from GHA IPs — a 403 on every
        # path, homepage included, so the site is fingerprinting TLS rather
        # than blocking by UA or URL. Chrome impersonation via curl_cffi
        # restored 200 with intact WooCommerce markup (1.0MB, 24 listings on
        # page 1). Same pattern as tclke-ke/eamobitech-ke. See OPERATIONS.md
        # §8m.
        #
        # cffi stopped holding 2026-10-22: every leaf started throwing
        # curl_cffi's own HTTPError (a real HTTP error status under Chrome
        # TLS impersonation, not httpx's HTTPStatusError and not a
        # Timeout/ConnectTimeout) on two consecutive scheduled runs. Same
        # escalation signature smartdevices-ke/eamobitech-ke (§8n) and
        # audiocom-ke (§8t) already went through — escalated to
        # playwright-stealth. See OPERATIONS.md §8af.
        "client_type": "playwright-stealth",
        "leaf_to_urls": {
            "inverters": ["https://solarshop.co.ke/product-category/solar-inverters"],
            "solar-batteries": ["https://solarshop.co.ke/product-category/solar-batteries", "https://solarshop.co.ke/product-category/solar-batteries/lithium-ion-batteries"],
        },
    },
    # solarstore-ke moved to scrapers/merchants/solarstore.py (WC Store API).
    # Their frontend theme throws WordPress critical errors (HTTP 500 on every
    # /product-category/*/ URL) as of 2026-08. Store API endpoint still works.
    # sollatek-ke moved to shopify_merchants.py — their store is Shopify at
    # shop.sollatek.com, not WooCommerce at sollatek.co.ke (which is the
    # corporate marketing site).
    # audiocom-ke deprecated 2026-09-29 — see scrapers/ingest.py for the
    # full writeup. Was moved to scrapers/merchants/audiocom.py (WC Store
    # API), which is now deleted.
    "camerastore-ke": {
        "meta": {"slug": "camerastore-ke", "name": "Camera Store Kenya", "base_url": "https://camerastoreke.co.ke"},
        "leaf_to_urls": {
            "audio": ["https://camerastoreke.co.ke/product-category/headphones", "https://camerastoreke.co.ke/product-category/headphones/boya-headphones", "https://camerastoreke.co.ke/product-category/headphones/maono-headphones"],
            "cameras": ["https://camerastoreke.co.ke/product-category/camera-lens/canon-camera-lens", "https://camerastoreke.co.ke/product-category/camera-lens/nikon-camera-lens", "https://camerastoreke.co.ke/product-category/camera-lens/sony-camera-lens"],
        },
    },
    # eamobitech-ke deprecated 2026-09-15: escalated past playwright-stealth,
    # the top of this codebase's client_type ladder (grep `client_type ==`
    # in scrapers/common/*.py — nothing stronger exists). §8n flipped it
    # cffi -> playwright-stealth (#43) on 2026-09-07 after cffi started
    # getting curl_cffi's own RetryError[HTTPError]; §8o found it never
    # held — every leg raises PlaywrightPoliteClient's own RuntimeError
    # (scrapers/common/base.py:153/166 — either "JS-refresh challenge
    # unresolved" or "Cloudflare challenge unresolved ... title='Just a
    # moment...'"), meaning stealth Chromium gets a real response but
    # Cloudflare still serves it a challenge page. This pass (runs
    # 34738650798 -> 34878569812, 2026-09-13 -> 2026-09-14) confirms it:
    # every leaf in all 4 scheduled runs logs
    # `RetryError: RetryError[<Future ... raised RuntimeError>]`, e.g. job
    # 104092070251. There has been no green run on any client_type since
    # #43 landed on 2026-09-07 — 8 consecutive scheduled runs, over a
    # week, zero recovery. playwright-stealth is the strongest client this
    # codebase has, and a challenge that survives stealth Chromium reads
    # as an IP-reputation block on the GHA runner pool — the same root
    # cause class as the Shopify batch deprecated in §8g, which needed the
    # same bar (a sustained block past the strongest available client)
    # before deprecating. 52 listings on record; catalog (cameras/
    # computers/phones/tablets/TVs) is fully covered by Jumia / Kilimall /
    # Phone Place / camerastore-ke / Dixons.
    "housewife-ke": {
        "meta": {"slug": "housewife-ke", "name": "Housewife's Paradise", "base_url": "https://housewifesparadise.com"},
        # WP Rocket + bot-mitigation on housewifesparadise.com serves a
        # JS-refresh shell (`setTimeout(...window.location.reload...)`) to
        # scripted clients on GitHub Actions IPs. Escalated in two stages:
        #   - 2026-08-11: plain httpx got the shell → moved to cffi (#15)
        #   - 2026-08-21: cffi now gets the shell too. Every category logged
        #     `page1 zero cards (status 200, ...window.location.reload...)`
        #     in run 32485421591 → ScraperYieldTooLow. curl_cffi can't clear
        #     it because nothing executes the JS.
        # Only a real browser can ride out the reload, so: playwright-stealth
        # — the same escalation megatech-ke made on 2026-08-11 (#19) and the
        # same path patabay-ke / wc-hisense-kenya-ke took. Selectors and URLs
        # unchanged; both clients still parse 20 cards/page from a
        # residential IP. Depends on the reload handling in
        # _is_js_refresh_shell (scrapers/common/base.py) — without it
        # Playwright reads the DOM before the shell reloads and yields zero
        # just like cffi.
        "client_type": "playwright-stealth",
        "leaf_to_urls": {
            "audio": ["https://housewifesparadise.com/product-category/bluetooth-speakers"],
            "blenders": ["https://housewifesparadise.com/product-category/small-domestic-appliances/blenders", "https://housewifesparadise.com/product-category/small-domestic-appliances/hand-mixers", "https://housewifesparadise.com/product-category/small-domestic-appliances/juicers"],
            "cooking": ["https://housewifesparadise.com/product-category/cookers", "https://housewifesparadise.com/product-category/cookers/samsung-cookers", "https://housewifesparadise.com/product-category/cookers/scl-cookers"],
            "ironing-laundry": ["https://housewifesparadise.com/product-category/small-domestic-appliances/garment-steamers", "https://housewifesparadise.com/product-category/small-domestic-appliances/iron-boxes"],
            "kettles": ["https://housewifesparadise.com/product-category/small-domestic-appliances/kettles"],
            "phones": ["https://housewifesparadise.com/product-category/mobile-phones"],
            "refrigerators": ["https://housewifesparadise.com/product-category/refrigerators-freezers", "https://housewifesparadise.com/product-category/refrigerators-freezers/lg-bottom-mount-refrigerators"],
            "toasters": ["https://housewifesparadise.com/product-category/small-domestic-appliances/sandwich-makers", "https://housewifesparadise.com/product-category/small-domestic-appliances/toasters"],
            "tvs": ["https://housewifesparadise.com/product-category/tvs"],
            "washers-dryers": ["https://housewifesparadise.com/product-category/home-appliances/lg-dishwashers", "https://housewifesparadise.com/product-category/washing-machines"],
        },
    },
    "armco-ke": {
        "meta": {"slug": "armco-ke", "name": "Armco Kenya", "base_url": "https://armcokenya.com"},
        "leaf_to_urls": {
            "audio": ["https://armcokenya.com/product-category/home-entertainment/soundbars-and-boom-boxes-kenya"],
            "blenders": ["https://armcokenya.com/product-category/kitchen-appliances/blenders", "https://armcokenya.com/product-category/kitchen-appliances/food-processors", "https://armcokenya.com/product-category/kitchen-appliances/hand-mixers"],
            "cooking": ["https://armcokenya.com/product-category/kitchen-appliances/microwaves", "https://armcokenya.com/product-category/kitchen-appliances/portable-cookers", "https://armcokenya.com/product-category/kitchen-appliances/table-top-cooker"],
            "ironing-laundry": ["https://armcokenya.com/product-category/small-appliances/irons"],
            "kettles": ["https://armcokenya.com/product-category/kitchen-appliances/kettles", "https://armcokenya.com/product-category/small-appliances/kettles"],
            "refrigerators": ["https://armcokenya.com/product-category/large-appliances/chest-freezers", "https://armcokenya.com/product-category/large-appliances/refrigerators"],
            "toasters": ["https://armcokenya.com/product-category/kitchen-appliances/toaster"],
            "tvs": ["https://armcokenya.com/product-category/home-entertainment/televisions"],
            "washers-dryers": ["https://armcokenya.com/product-category/large-appliances/dryer", "https://armcokenya.com/product-category/large-appliances/washing-machines"],
        },
    },
    # newmatic-ke moved to scrapers/merchants/newmatic.py (WC Store API path).
    "nextbuy-ke": {
        "meta": {"slug": "nextbuy-ke", "name": "NextBuy Kenya", "base_url": "https://nextbuy.co.ke"},
        # TLS-fingerprint block on GHA IPs since 2026-11-18: every leaf now
        # logs a bare `RetryError[HTTPStatusError]` on the default "polite"
        # (plain httpx) client, with no "zero cards" or "matched but zero
        # extracted" diagnostic — the GET itself is rejected before any HTML
        # comes back. This replaces the Astra-theme selector-drift signature
        # this merchant showed since 2026-10-09 (zero recurrence of it in the
        # last 2 scheduled runs). Chrome TLS impersonation is the established
        # fix for this signature (tclke-ke, smartphoneskenya-ke, zuka-ke,
        # jojabo-ke).
        "client_type": "cffi",
        "leaf_to_urls": {
            "phones": ["https://nextbuy.co.ke/product-category/phones-tablets/smartphones", "https://nextbuy.co.ke/product-category/like-new-electronics/certified-pre-owned-iphones", "https://nextbuy.co.ke/product-category/like-new-electronics/used-samsung-phones"],
        },
    },
    # pricepoint-ke moved to scrapers/merchants/pricepoint.py (WC Store API).
    "phoneshop-ke": {
        "meta": {"slug": "phoneshop-ke", "name": "Phone Shop Kenya", "base_url": "https://phoneshopkenya.co.ke"},
        # Category pages render fine from a real browser but plain httpx
        # gets back a stripped/challenge shell from GitHub Actions IPs —
        # zero product cards, silent zero-yield. Chrome TLS impersonation
        # (curl_cffi) unblocks the same URLs.
        "client_type": "cffi",
        # Mixed PS5 / Switch / Xbox on one page; wc_batch dispatches per
        # title via classify_console_leaf into the right console leaf.
        "console_urls": [
            "https://phoneshopkenya.co.ke/product-category/games-and-consoles/consoles",
        ],
        "leaf_to_urls": {
            "audio": ["https://phoneshopkenya.co.ke/product-category/headphones"],
            "cameras": ["https://phoneshopkenya.co.ke/product-category/content-creator-kit/cameras", "https://phoneshopkenya.co.ke/product-category/insta-360-cameras"],
            "console-accessories": ["https://phoneshopkenya.co.ke/product-category/gaming-controllers", "https://phoneshopkenya.co.ke/product-category/gaming-headsets-2", "https://phoneshopkenya.co.ke/product-category/headphones/gaming-headsets"],
            "laptops": ["https://phoneshopkenya.co.ke/product-category/macbook"],
            "phone-tablet-accessories": ["https://phoneshopkenya.co.ke/product-category/accessories", "https://phoneshopkenya.co.ke/product-category/mobile-accessories"],
            "phones": ["https://phoneshopkenya.co.ke/product-category/apple-phones", "https://phoneshopkenya.co.ke/product-category/asus-phones", "https://phoneshopkenya.co.ke/product-category/blackview-phones"],
            "tablets": ["https://phoneshopkenya.co.ke/product-category/apple-ipad", "https://phoneshopkenya.co.ke/product-category/amazon-tablets", "https://phoneshopkenya.co.ke/product-category/galaxy-tablet"],
        },
    },
    # bestbuyy-ke and tdk-ke deferred: their category pages trigger a
    # stronger Cloudflare Turnstile than their homepages did, so Playwright
    # hits the challenge repeatedly, exhausts retries, and blows the job
    # timeout for a batch fetch. Bringing them online would need either
    # residential-proxy Playwright or a per-URL warm-up phase; neither is
    # worth the cost right now given the categories they cover already have
    # heavy coverage from Jumia/Kilimall/Hotpoint/etc.
    # overtech-ke deprecated 2026-08-29: escalated past the 2026-08-04
    # curl_cffi fix to a network-layer block — every leaf on both the
    # 2026-08-28 11:22 and 22:18 scheduled runs exited as
    # RetryError[Future ... raised Timeout] with no HTTP response at all
    # (runs 33166873237 and 33216269580), same signature as zuka-ke and
    # nairobitvshop-ke. DNS still resolves (overtech.co.ke is not dead),
    # so this is GitHub Actions IPs being dropped at the network layer,
    # not a dead domain or a TLS/challenge fix. Residential-proxy
    # Playwright is the only path back and isn't cost-justified for a
    # 239-listing catalog (audio/cameras/laptops/accessories) that's
    # already covered by Jumia/Kilimall/Hotpoint/Phone Place. See
    # OPERATIONS.md §8k.
    # hisense-kenya-ke deprecated 2026-10-29: the site itself is down, not
    # bot-blocked. Every leaf has returned a real HTTP 200 since the
    # 2026-10-24 15:55 scheduled run (8/8 consecutive runs) whose body is a
    # placeholder page — <title>Hisense Kenya is under construction</title>
    # — identical across all 5 leaves (audio/cooking/refrigerators/tvs/
    # washers-dryers) and unchanged for 4+ days. That's not the Cloudflare
    # Turnstile challenge this entry used to fight (no challenge markup, no
    # 403 — a genuine 200 with the merchant's own placeholder content), so
    # no client_type escalation applies; it's the same "the catalog is
    # genuinely gone" shape as tclke-ke's SPA-shell rebuild, just with a
    # literal "under construction" notice instead of an empty app shell.
    # 73 listings; TV/appliance catalog is deeply covered elsewhere:
    # Hotpoint, TCL Kenya, Ramtons, Dixons, Fivestar, Housewife's Paradise.
    # Not worth re-wiring if/when the site comes back — re-discover from
    # scratch then, since category URLs may well have changed too.
    # pixels-ke deprecated 2026-11-17: hosting account suspended, not
    # bot-blocked. Every leaf (cameras/laptops/phones/tablets) has returned
    # a real HTTP 200 since the 2026-11-15 07:15 scheduled run (4/4
    # consecutive runs through 2026-11-16 21:59) whose body is a host-level
    # placeholder — <title>Website Suspended</title> — identical across all
    # leaves and unchanged for 2+ days. Same "the catalog is genuinely gone"
    # shape as hisense-kenya-ke's "under construction" page: a genuine 200
    # with no challenge markup and no WooCommerce DOM, so no client_type
    # escalation applies. 50 listings; phone/laptop/tablet/camera catalog is
    # deeply covered elsewhere: Jumia, Kilimall, Phone Place, Avechi. Not
    # worth re-wiring if/when the site comes back — re-discover from scratch
    # then, since category URLs may well have changed too. See
    # run 43965574920 and OPERATIONS.md (CONTEXT.md §8ak).
    # nairobitvshop-ke deprecated 2026-08-11 — compound failure:
    #   1. GHA IPs get ConnectTimeout at the network layer (same LiteSpeed-
    #      style packet drop as zuka-ke; residential-proxy-only fix).
    #   2. /product-category/tvs/ + /television/ both return 404 even from
    #      KE residential IPs — the leaf_to_urls have gone stale on top of
    #      the CI block.
    # TV catalog is deeply covered elsewhere: Hotpoint, TCL Kenya, Ramtons,
    # Dixons, Fivestar, Housewife's Paradise. Not worth per-URL rediscovery
    # + residential proxy to revive.
}
