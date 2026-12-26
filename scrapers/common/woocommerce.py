"""Shared WooCommerce scraping helper.

Most Kenyan WordPress shops use the standard WooCommerce theme structure:
    <li class="product">
      <a href="...">
        <img src="...">
        <h2 class="woocommerce-loop-product__title">Title</h2>
        <span class="price"><bdi>KSh 12,345</bdi></span>
      </a>
    </li>

Pagination is standard `/page/<N>/`. This helper handles the fetch + parse
so each merchant module is just merchant metadata + a leaf → URL map.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from decimal import Decimal

from selectolax.parser import HTMLParser

from scrapers.common.base import CffiPoliteClient, PlaywrightPoliteClient, PoliteClient, RawListing

_PRICE_RE = re.compile(r"[\d,]+")

# Known WooCommerce lazy-load / preloader placeholders. Merchants inject these
# into <img src> and put the real URL in data-src / data-lazy-src. If we
# accidentally pick up the placeholder as the product image, the shopper sees
# an animated "loading" GIF that never resolves.
_PLACEHOLDER_MARKERS = (
    "prod_loading",       # Avechi's Merto theme
    "loading.gif",
    "loader.gif",
    "placeholder.png",
    "placeholder.jpg",
    "placeholder.svg",
    "blank.gif",
    "blank.png",
    "no-image",
    "noimage",
    "spinner.gif",
    "spacer.gif",
    "spacer.png",
)


def is_placeholder_image(url: str | None) -> bool:
    """True when the URL looks like a lazy-load placeholder rather than a
    real product photo."""
    if not url:
        return False
    lower = url.lower()
    if lower.startswith("data:image") or "svg+xml" in lower:
        return True
    return any(marker in lower for marker in _PLACEHOLDER_MARKERS)


def _first_real_image(*candidates: str | None) -> str | None:
    """Return the first candidate that's non-empty AND not a placeholder."""
    for c in candidates:
        if c and not is_placeholder_image(c):
            return c
    return None


def _parse_price(raw: str) -> Decimal | None:
    """Grab the first number-run out of a WooCommerce price string like
    'KSh 12,345' or 'KShs 45,000.00' or 'KSh 12,000 – KSh 15,000'."""
    m = _PRICE_RE.search(raw or "")
    if not m:
        return None
    try:
        return Decimal(m.group(0).replace(",", ""))
    except Exception:  # noqa: BLE001
        return None


def _extract_product(card, base_url: str, merchant_slug: str, category_slug: str) -> RawListing | None:
    a = card.css_first("a[href]")
    # WooCommerce default is .woocommerce-loop-product__title (h2), but themes
    # customize this heavily. Avechi uses h3.product-name, iStore uses the
    # default, Gadget World is close to default. Try known customizations
    # before falling back to any h2/h3 in the card, and as a last resort the
    # img alt attribute — Patabay's theme (and Phone Place's card variant)
    # ship the visible product name only via img alt, no text-title element.
    title_node = (
        card.css_first(".woocommerce-loop-product__title")
        or card.css_first(".product-name")
        or card.css_first(".product-title")
        or card.css_first("h2")
        or card.css_first("h3")
    )
    # `ins` FIRST. On a discounted product WooCommerce renders both prices:
    #
    #   <span class="price">
    #     <del><bdi>KSh18,995.00</bdi></del>
    #     <ins><bdi>KSh14,995.00</bdi></ins>
    #   </span>
    #
    # `.price bdi` matches the first bdi in document order, which is the one
    # inside <del> — the price BEFORE the discount. This chain used to try it
    # first, so the `.price ins bdi` branch below could never be reached and
    # every sale item across every WooCommerce merchant was stored at its
    # pre-sale price. A shopper sent to a listing we advertised at 18,995 was
    # charged 14,995: we over-reported, which is the failure direction a
    # price-comparison site can least afford.
    price_node = (
        card.css_first(".price ins bdi")
        or card.css_first(".price ins .amount")
        or card.css_first(".price bdi")
        or card.css_first(".price .amount")
        or card.css_first(".price")
    )
    img = card.css_first("img")
    if not (a and price_node):
        return None
    href = a.attributes.get("href", "")
    product_url = href if href.startswith("http") else base_url.rstrip("/") + href
    title = title_node.text(strip=True) if title_node else ""
    if not title and img:
        title = (img.attributes.get("alt") or "").strip()
    if not title:
        return None
    price = _parse_price(price_node.text(strip=True))
    if price is None or price <= 0:
        return None
    image_url: str | None = None
    if img:
        # Try lazy-load attributes BEFORE `src`. On Avechi and many other
        # Merto/WoodMart-style themes, `src` is a placeholder GIF and the
        # real URL lives in `data-src`. Precedence matters — this used to
        # be an `if/else` ternary chained with `or` that silently dropped
        # the `data-src` fallback whenever `data-srcset` was absent.
        srcset_first = None
        srcset_raw = img.attributes.get("data-srcset") or ""
        if srcset_raw:
            srcset_first = srcset_raw.split()[0]
        image_url = _first_real_image(
            img.attributes.get("data-lazy-src"),
            img.attributes.get("data-src"),
            srcset_first,
            img.attributes.get("src"),
        )
    return RawListing(
        merchant_slug=merchant_slug,
        merchant_sku=None,
        url=product_url,
        title=title,
        price_kes=price,
        in_stock=True,
        image_url=image_url,
        category_slug=category_slug,
    )


async def fetch_woocommerce_category(
    category_base_url: str,
    max_pages: int,
    merchant_slug: str,
    category_slug: str,
    site_base_url: str,
    client_type: str = "polite",
) -> AsyncIterator[RawListing]:
    """Iterate a WooCommerce category page + `/page/N/` up to `max_pages`.

    Yields RawListing for each product card found. Silently stops when a
    page returns no cards (layout drift or last-page-reached).

    `client_type="cffi"` switches to CffiPoliteClient for Cloudflare-shielded
    merchants that fingerprint TLS (403 on plain httpx). `client_type=
    "playwright"` swaps in a headless-Chromium client for merchants that
    also require JS-challenge resolution (Cloudflare Turnstile etc.).
    Default stays polite httpx so existing callers don't change behaviour.
    """
    if client_type == "playwright":
        client = PlaywrightPoliteClient()
    elif client_type == "playwright-stealth":
        client = PlaywrightPoliteClient(stealth=True)
    elif client_type == "cffi":
        client = CffiPoliteClient()
    else:
        client = PoliteClient()
    try:
        for page in range(1, max_pages + 1):
            url = category_base_url.rstrip("/") + "/"
            if page > 1:
                url = url + f"page/{page}/"
            try:
                resp = await client.get(url)
            except Exception as exc:  # noqa: BLE001
                # Log the underlying HTTP error on page 1 so a merchant that
                # started returning 403/429/500 doesn't just show up as a
                # silent zero-yield → ScraperYieldTooLow. Same pattern as
                # shopify.py's page-1 diagnostic. Subsequent pages fail quiet
                # (normal end-of-pagination indistinguishable from transient).
                if page == 1:
                    # Both PoliteClient and CffiPoliteClient wrap .get() in
                    # @retry, so exc is almost always tenacity's RetryError —
                    # and RetryError.__str__ only echoes the failed Future's
                    # *class name* ("raised HTTPError"), not its message, so
                    # the actual status code/body never reached this print
                    # (jojabo-ke, OPERATIONS log: identical "RetryError:
                    # RetryError[<Future ... raised HTTPError>]" on every
                    # category even after the cffi fix landed, with no way to
                    # tell a live 403 from something else). Unwrap to the
                    # last attempt's real exception when tenacity gave us one.
                    detail: BaseException = exc
                    last_attempt = getattr(exc, "last_attempt", None)
                    if last_attempt is not None:
                        inner = last_attempt.exception()
                        if inner is not None:
                            detail = inner
                    print(
                        f"[wc] {merchant_slug}/{category_slug} page1 GET failed: "
                        f"{type(detail).__name__}: {detail}"
                    )
                return
            html = HTMLParser(resp.text)
            cards = html.css("li.product") or html.css(".product")
            if not cards:
                # Selector-rot canary: page 1 with no cards means the site
                # served a 200 but the WC theme changed or the URL is now
                # something else. Prints the response head so we can tell
                # 'empty catalog' from 'challenge page' from 'wrong URL'
                # without hunting Render logs.
                #
                # 300 chars isn't enough to tell a bot-mitigation shell from
                # a genuine non-WooCommerce rebuild apart — armco-ke has
                # logged this exact signature every scheduled run since
                # 2026-09-29 (20+ consecutive windows per OPERATIONS.md
                # §8u-§8ae) and every pass stalls on the same wall: the
                # 300-char head shows a real 200 response with WC-theme
                # boilerplate stripped out, but cuts off before any
                # `window.location.reload` / challenge marker OR any
                # SPA-framework marker (`__NEXT_DATA__`, `id="root"`, a
                # `<script type="module" src=...>` bundle tag) would appear,
                # so neither "still-blockable with playwright-stealth" nor
                # "genuinely migrated off WooCommerce" can be confirmed.
                # Widened to 800 chars, matching the snippet size already
                # used below for the "matched but zero extracted" canary
                # (nextbuy-ke, §8z), so the next run's log can actually
                # settle this instead of reproducing the same inconclusive
                # 300-char snippet a 21st time.
                if page == 1:
                    # 300 chars wasn't enough to reach past a long <head> (meta
                    # tags, inline CSS) into any <script> a JS-refresh shell
                    # puts in <body> — armco-ke's 2026-11-04 zero-cards log cut
                    # off mid-<!-- comment --> in <head> with no way to tell
                    # whether a reload script follows. Widened so the next
                    # triage can actually match the playbook signature instead
                    # of guessing from a truncated snippet. 2000 chars also
                    # covers the armco-ke case described above (800 was the
                    # originally-proposed width; the wider snippet subsumes it).
                    body_head = (resp.text or "")[:2000].replace("\n", " ")
                    print(
                        f"[wc] {merchant_slug}/{category_slug} page1 zero cards "
                        f"(status {resp.status_code}, body head): {body_head!r}"
                    )
                return
            extracted_any = False
            for card in cards:
                listing = _extract_product(card, site_base_url, merchant_slug, category_slug)
                if listing:
                    extracted_any = True
                    yield listing
            if page == 1 and not extracted_any:
                # Cards matched the selector but every one failed extraction
                # (no anchor+price, or no title) — a silent zero-yield with
                # none of the above prints to explain it, since _extract_product
                # returns None with no diagnostic of its own. Report which of
                # anchor/price/title was missing on the first card, and widen
                # the snippet past just the opening <li>'s class list — 300
                # chars wasn't enough to see inside it on nextbuy-ke's Astra
                # theme (OPERATIONS.md §8z), only the class attribute — so a
                # site that switched card markup shows up as a readable
                # signature instead of a bare ScraperYieldTooLow with no clue
                # why.
                #
                # 800 chars (the first widening, §8z) still wasn't enough:
                # nextbuy-ke has logged anchor=True price=False title=True on
                # this exact card every scheduled run since 2026-10-09 (see
                # OPERATIONS.md §8z-§8af), and the 800-char head only reaches
                # as far as the `<img>` tag inside the card's media wrapper
                # — it cuts off before the price markup the merchant's
                # custom "nb-product-card" theme actually uses, which is
                # the one thing every one of those passes needed to pick a
                # new selector instead of re-confirming the same gap a 10th
                # time. Widened to 4000 chars to clear a single product
                # card's full markup.
                first_card = cards[0]
                has_anchor = bool(first_card.css_first("a[href]"))
                has_price = bool(
                    first_card.css_first(".price ins bdi")
                    or first_card.css_first(".price ins .amount")
                    or first_card.css_first(".price bdi")
                    or first_card.css_first(".price .amount")
                    or first_card.css_first(".price")
                )
                has_title = bool(
                    first_card.css_first(".woocommerce-loop-product__title")
                    or first_card.css_first(".product-name")
                    or first_card.css_first(".product-title")
                    or first_card.css_first("h2")
                    or first_card.css_first("h3")
                )
                # 800 chars wasn't enough either — nextbuy-ke's 2026-11-04 log
                # cut off mid-<img src> URL, before the price markup the
                # anchor/price/title flags above are trying to explain. Widened
                # for the same reason as the body_head snippet above, and then
                # again to 4000 to clear a single product card's full markup.
                first_card_head = (first_card.html or "")[:4000]
                # When none of the known .price selectors match, the price
                # markup may simply live past the start of a card built on a
                # bespoke BEM-style theme (nextbuy-ke's "nb-product-card__*"
                # classes, for one) rather than being absent. Probe for ANY
                # element whose class attribute contains "price" and print its
                # own snippet separately, so the next pass can see the real
                # markup instead of just confirming (again) that the known
                # selectors don't match.
                price_like_snippet = None
                if not has_price:
                    price_like_node = first_card.css_first('[class*="price"]')
                    if price_like_node is not None:
                        price_like_snippet = (price_like_node.html or "")[:300]
                print(
                    f"[wc] {merchant_slug}/{category_slug} page1 {len(cards)} card(s) "
                    f"matched but zero extracted (selector drift?) "
                    f"anchor={has_anchor} price={has_price} title={has_title} "
                    f"price_like_element={price_like_snippet!r}: "
                    f"{first_card_head!r}"
                )
    finally:
        await client.aclose()
