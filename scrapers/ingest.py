"""Run one merchant's scraper end-to-end: fetch → match → upsert listing → record price history."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func
from sqlmodel import Session, select

from app.pricing import title_looks_like_instalment
from db.models import Listing, Merchant, PriceHistory
from db.session import engine, init_db
from matching.match import match_or_create_product
from scrapers.common.base import RawListing

# Post-run sanity check threshold. See _assert_yield_healthy for context.
#
# Lowered 20 → 5 on 2026-08-21: finetech-ke's domain lapsed (NXDOMAIN) and
# every scrape since ~2026-08-05 yielded zero, but with only 12 listings on
# record it sat under the old floor, so the leg exited 0 and nothing went
# red for 400h. Safe to lower because the false positives this floor exists
# to suppress come from per-category legs (all-phones, all-tvs…) whose
# `prior_count` is the merchant's whole-catalog total — Jumia 2301, Kilimall
# 1679, Hotpoint 217. Those are nowhere near either threshold, so the only
# merchants whose behaviour changes are the 5-19-listing ones, and every one
# of those is a single-leg full-catalog scrape where zero genuinely is a
# failure.
MIN_PRIOR_LISTINGS_FOR_CHECK = 5

# Reject a listing whose price is too large to be a real consumer-electronics
# price in KES. This is an input-validation guard, not a parser fix: the
# scraper reads these correctly and the merchant is publishing them.
#
# smartdevices-ke serves prices inflated by a factor of ~1e6 on some products.
# Their own category HTML carries, verbatim:
#
#   <bdi><span class="woocommerce-Price-currencySymbol">KSh</span>86,000,000,000.00</bdi>
#
# That is KSh 86 billion for a washing machine — 86,000 x 1e6. _parse_price
# faithfully returns 86000000000, and the row lands in the DB. Ten such rows
# were live, and they were the only listings above KSh 10m in the entire
# catalog. They inflated every price-spread figure the site computes: the
# homepage gap cards, the product page's "Dearest" panel, and the category
# grid's "Save up to" line all derive from max(price).
#
# 20m is deliberately loose. The most expensive genuine live listing is a
# Hisense 116" TV at 2,499,995, so this leaves roughly 8x headroom and will
# not clip a real product; anything above it has been a data fault every time.
# The floor stays at "> 0", enforced by the scrapers themselves.
MAX_PLAUSIBLE_PRICE_KES = Decimal("20000000")


class ImplausiblePrice(ValueError):
    """A scraped price outside the range a real listing can occupy."""


def price_is_plausible(price: Decimal) -> bool:
    """True when `price` is inside the range we are willing to store.

    Kept as a predicate so both the ingest path and its tests read the same
    rule, and so a future floor (minimum price) has an obvious home.
    """
    return Decimal(0) < price <= MAX_PLAUSIBLE_PRICE_KES


class ScraperYieldTooLow(RuntimeError):
    """Raised when a scrape produced literal zero rows on a merchant that
    previously had a healthy catalog. Fails the matrix leg loudly so the
    Telegram alert fires instead of a green CI + silently-stale DB.
    """


def _assert_yield_healthy(
    *, merchant_slug: str, prior_count: int, yielded_count: int
) -> None:
    """Check for the literal silent-zero failure mode.

    Original design used a 50% drop threshold, which turned out to be
    wrong. Many merchants are scraped across N per-category targets (e.g.
    Jumia via all-phones, all-laptops, all-tvs, etc.). Each per-category
    leg only yields its own category, but the merchant's total listing
    count includes all categories, so `yielded_count` is naturally a
    small fraction of `prior_count` for those legs. The 50% drop guard
    fired on every one of them — 25 false-positive Telegram pages on
    2026-07-16 before this was tightened.

    Corrected rule: only fire on `yielded_count == 0 AND prior_count >=
    MIN_PRIOR_LISTINGS_FOR_CHECK`. That's the exact case the guard was
    designed for (xiaomi's site rebuild produced 0 rows for 12 cron
    cycles). Legitimate inventory shifts / partial-catalog scrapes don't
    trigger. Larger drops that aren't zero still show up on
    /admin/scrapes as an unusually old `last_checked_at` for the
    untouched listings — that's the manual-observation layer.
    """
    if prior_count < MIN_PRIOR_LISTINGS_FOR_CHECK:
        return
    if yielded_count == 0:
        raise ScraperYieldTooLow(
            f"{merchant_slug}: yielded ZERO listings but had "
            f"{prior_count} on record. Almost certainly a site rebuild "
            f"or bot posture change — investigate the scraper's "
            f"selectors before the DB decays further."
        )


def _is_deadlock(exc: Exception) -> bool:
    """True when a SQLAlchemy exception wraps a Postgres deadlock (SQLSTATE
    40P01). Detected via message substring so we don't have to import
    psycopg here (SQLite test envs don't have it)."""
    return "deadlock" in str(exc).lower()


def _reject(session: Session, raw: RawListing, merchant_id: int, reason: str) -> None:
    """Refuse a scraped row, and retire the listing it would have updated.

    Declining to write is only half the job. Nothing in this pipeline ever
    marks a listing out of stock on its own: `in_stock` is only ever set from
    a scrape's own value, and there is no sweep for rows that stop appearing.
    So a row we start rejecting would otherwise freeze — keeping in_stock=True
    and its last price forever, still live on the site, with last_checked_at
    stuck at the last time we accepted it. A guard that silently pins a stale
    price is worse than no guard.

    Retiring by URL rather than by (product, merchant) is deliberate: finding
    the product means calling the matcher, which is a write, and that is the
    orphan-product problem the caller rejects early to avoid.

    Marks out of stock rather than deleting, because it is reversible. If the
    merchant goes back to quoting a normal price, the next scrape upserts the
    same row and flips in_stock back to True on its own.
    """
    existing = session.exec(
        select(Listing)
        .where(Listing.merchant_id == merchant_id)
        .where(Listing.url == raw.url)
    ).first()
    retired = ""
    if existing is not None and existing.in_stock:
        existing.in_stock = False
        existing.last_checked_at = datetime.now(UTC)
        session.add(existing)
        session.commit()
        retired = f" — retired listing {existing.id}"
    else:
        # Roll back any autoflush side effects so the txn stays clean for the
        # next iteration.
        session.rollback()
    print(
        f"[ingest] rejected {reason} from merchant_id={merchant_id} "
        f"({raw.title[:60]!r}){retired}. Source: {raw.url}"
    )


def _upsert_one_listing(session: Session, raw: RawListing, merchant_id: int) -> None:
    """Match a RawListing to a Product (creating one if needed) and upsert
    the corresponding Listing + PriceHistory rows. Commits the whole unit
    at the end so its locks release before the next listing starts.

    Extracted from `_consume` so the retry-on-deadlock loop there can call
    the same body twice without duplicating logic.
    """
    from scrapers.common.image_hosts import is_blocked_image_host
    from scrapers.common.woocommerce import is_placeholder_image

    # Validate before matching. A rejected row must not create a Product
    # either: match_or_create_product is a write, so letting one through to
    # it would leave an orphan product behind with no sellable listing.
    price = Decimal(raw.price_kes)
    if not price_is_plausible(price):
        _reject(
            session, raw, merchant_id,
            f"implausible price {price} (max {MAX_PLAUSIBLE_PRICE_KES})",
        )
        return
    if title_looks_like_instalment(raw.title):
        # A deposit is not the price of the product. Rejecting here rather
        # than only filtering at read time keeps Listing.price_kes meaning
        # one thing: what this merchant charges for this item, today.
        _reject(session, raw, merchant_id, "instalment or deposit pricing")
        return

    # An image we already know the shopper's browser cannot load is worth
    # less than no image at all: storing one both shows a blank tile *and*
    # blocks every later merchant from supplying a working one, because the
    # promotion below only ever fired on a NULL. Treat it as absent from
    # here on so a sibling listing can win instead.
    usable_image = (
        raw.image_url
        if raw.image_url and not is_blocked_image_host(raw.image_url)
        else None
    )

    product = match_or_create_product(
        session,
        title=raw.title,
        image_url=usable_image,
        category=raw.category_slug,
        description=raw.description,
    )
    if not product:
        # Unparseable title — nothing to write. Roll back any autoflush
        # side effects so the txn stays clean for the next iteration.
        session.rollback()
        return

    # Promote a listing image to the product when the product has none.
    # Same as before: fixes the "first merchant had no image, second one
    # does" gap. Placeholder GIFs are rejected so they don't stick.
    #
    # It also now *replaces* an image already stored from a blocked host.
    # That upgrade matters more than it sounds: first-writer-wins meant the
    # products with the most merchants — the ones the default `shops` sort
    # puts at the top of every category page — were the likeliest to have
    # been claimed early by a blocking host and could never recover. On
    # 2026-10-26, 84-100% of phones with 6+ merchants carried an unloadable
    # image against 5.7% of single-merchant ones. See OPERATIONS.md §8ag.
    if (
        usable_image
        and not is_placeholder_image(usable_image)
        and (not product.image_url or is_blocked_image_host(product.image_url))
    ):
        product.image_url = usable_image
        session.add(product)

    listing = session.exec(
        select(Listing).where(
            Listing.product_id == product.id,
            Listing.merchant_id == merchant_id,
        )
    ).first()

    now = datetime.now(UTC)

    if listing:
        # Record an observation when the offer MATERIALLY changed, not on
        # every sighting. PriceHistory doubles as the "when did this page
        # last actually change" signal the sitemap's <lastmod> reads, so a
        # row here is a claim that a shopper would see something different.
        #
        # Stock is part of that and used to be missed: a listing flipping
        # to sold-out removes a whole row from "Where to buy" and can change
        # the cheapest price, but while this only checked price it left no
        # trace at all. PriceHistory has always carried an in_stock column;
        # until now it only ever recorded the stock at the moment of a price
        # change, which made it unreliable for reconstructing availability.
        price_changed = listing.price_kes != price
        stock_changed = listing.in_stock != raw.in_stock
        listing.price_kes = price
        listing.url = raw.url
        listing.title_on_merchant = raw.title
        listing.in_stock = raw.in_stock
        listing.last_checked_at = now
        session.add(listing)
        if price_changed or stock_changed:
            session.add(
                PriceHistory(
                    listing_id=listing.id,
                    price_kes=price,
                    in_stock=raw.in_stock,
                    observed_at=now,
                )
            )
    else:
        listing = Listing(
            product_id=product.id,
            merchant_id=merchant_id,
            merchant_sku=raw.merchant_sku,
            url=raw.url,
            title_on_merchant=raw.title,
            price_kes=price,
            in_stock=raw.in_stock,
            last_checked_at=now,
        )
        session.add(listing)
        session.flush()
        session.add(
            PriceHistory(
                listing_id=listing.id,
                price_kes=price,
                in_stock=raw.in_stock,
                observed_at=now,
            )
        )

    session.commit()


async def _consume(
    stream: AsyncIterator[RawListing],
    merchant_meta: dict,
    check_yield: bool = False,
) -> None:
    """Ingest a scraper's async stream of RawListings.

    The scraper module owns its merchant metadata (slug, name, base_url) so the
    first live run against a fresh DB can upsert the merchant row without any
    seed step. This is what makes the prod deploy work: nothing needs to be
    manually loaded into Neon before the cron scrape fires.

    Each RawListing commits in its own transaction so row locks release
    between iterations. The old design held one giant transaction across
    the whole async stream — with N matrix jobs running concurrently, any
    two touching an overlapping listing row (e.g. Jumia solar-panels and
    Jumia inverters both re-scraping a hybrid inverter listing) deadlocked
    against each other in Postgres. Per-listing commits shrink the lock
    window to milliseconds and let a retry recover cleanly on the rare
    conflicts that remain.

    `check_yield` opts into the zero-yield guard. Only pass True for callers
    that scrape a merchant's WHOLE catalog in one call (xiaomi's fetch_all,
    Shopify batch, finetech/techstore/patabay/newmatic). Per-category
    callers (ramtons_refrigerators, phonesstore_audio, jumia_phones etc.)
    leave it False — a leg that legitimately yields 0 for a category the
    merchant just doesn't stock would false-positive.
    """
    from sqlalchemy.exc import OperationalError as _OperationalError

    init_db()
    with Session(engine) as session:
        slug = merchant_meta["slug"]
        merchant = session.exec(select(Merchant).where(Merchant.slug == slug)).first()
        if not merchant:
            merchant = Merchant(**merchant_meta)
            session.add(merchant)
            session.flush()  # populate merchant.id; committed by the first listing upsert
        merchant_id = merchant.id
        prior_count = session.exec(
            select(func.count(Listing.id)).where(Listing.merchant_id == merchant_id)
        ).one() or 0
        # Close the transaction opened by the two SELECTs above. Otherwise it
        # sits idle across the first HTTP fetch, holding a connection and a
        # snapshot for the whole fetch.
        #
        # This used to be load-bearing against Neon, whose Launch tier
        # defaulted idle_in_transaction_session_timeout to ~5 min and killed
        # the connection on any merchant slow to yield its first listing.
        # Render sets that timeout to 0 (verified on the instance), so an
        # idle transaction is no longer severed — but with max_connections
        # at a hard 103 and no autoscale, not pinning one across network
        # I/O is still the right shape. Subsequent iterations open their own
        # transactions via _upsert_one_listing.
        session.commit()
        yielded_count = 0

        async for raw in stream:
            yielded_count += 1
            # Retry deadlocked commits once with a short backoff. Postgres
            # kills the loser of a deadlock with SQLSTATE 40P01; the winner
            # keeps going. Retrying the same operation almost always
            # succeeds because the interleaving is unlikely to repeat.
            for attempt in range(2):
                try:
                    _upsert_one_listing(session, raw, merchant_id)
                    break
                except _OperationalError as exc:
                    session.rollback()
                    if _is_deadlock(exc) and attempt == 0:
                        await asyncio.sleep(0.25)
                        continue
                    # Non-deadlock error, or already retried — log and
                    # move on rather than aborting the whole scrape.
                    print(
                        f"[ingest] {slug}: failed to upsert {raw.url!r}: "
                        f"{type(exc).__name__}: {exc}"
                    )
                    break

    # Sanity check runs OUTSIDE the session block so the writes are already
    # committed. Only applied when the caller opted in — see docstring.
    if check_yield:
        _assert_yield_healthy(
            merchant_slug=merchant_meta["slug"],
            prior_count=prior_count,
            yielded_count=yielded_count,
        )


def run_jumia_phones() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_phones

    asyncio.run(_consume(fetch_phones(), MERCHANT_META))


def run_kilimall_phones() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_phones

    asyncio.run(_consume(fetch_phones(), MERCHANT_META))


def run_jumia_tablets() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_tablets

    asyncio.run(_consume(fetch_tablets(), MERCHANT_META))


def run_kilimall_tablets() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_tablets

    asyncio.run(_consume(fetch_tablets(), MERCHANT_META))


def run_jumia_laptops() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_laptops

    asyncio.run(_consume(fetch_laptops(), MERCHANT_META))


def run_kilimall_laptops() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_laptops

    asyncio.run(_consume(fetch_laptops(), MERCHANT_META))


def run_jumia_tvs() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_tvs

    asyncio.run(_consume(fetch_tvs(), MERCHANT_META))


def run_kilimall_tvs() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_tvs

    asyncio.run(_consume(fetch_tvs(), MERCHANT_META))


def run_jumia_refrigerators() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_refrigerators

    asyncio.run(_consume(fetch_refrigerators(), MERCHANT_META))


def run_kilimall_refrigerators() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_refrigerators

    asyncio.run(_consume(fetch_refrigerators(), MERCHANT_META))


def run_jumia_washers() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_washers_dryers

    asyncio.run(_consume(fetch_washers_dryers(), MERCHANT_META))


def run_kilimall_washers() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_washers_dryers

    asyncio.run(_consume(fetch_washers_dryers(), MERCHANT_META))


def run_jumia_cooking() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_cooking

    asyncio.run(_consume(fetch_cooking(), MERCHANT_META))


def run_kilimall_cooking() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_cooking

    asyncio.run(_consume(fetch_cooking(), MERCHANT_META))


def run_jumia_audio() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_audio

    asyncio.run(_consume(fetch_audio(), MERCHANT_META))


def run_kilimall_audio() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_audio

    asyncio.run(_consume(fetch_audio(), MERCHANT_META))


def run_jumia_cameras() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_cameras

    asyncio.run(_consume(fetch_cameras(), MERCHANT_META))


def run_kilimall_cameras() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_cameras

    asyncio.run(_consume(fetch_cameras(), MERCHANT_META))


def run_jumia_blenders() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_blenders

    asyncio.run(_consume(fetch_blenders(), MERCHANT_META))


def run_kilimall_blenders() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_blenders

    asyncio.run(_consume(fetch_blenders(), MERCHANT_META))


def run_jumia_toasters() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_toasters

    asyncio.run(_consume(fetch_toasters(), MERCHANT_META))


def run_kilimall_toasters() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_toasters

    asyncio.run(_consume(fetch_toasters(), MERCHANT_META))


def run_jumia_kettles() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_kettles

    asyncio.run(_consume(fetch_kettles(), MERCHANT_META))


def run_kilimall_kettles() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_kettles

    asyncio.run(_consume(fetch_kettles(), MERCHANT_META))


def run_jumia_irons() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_irons

    asyncio.run(_consume(fetch_irons(), MERCHANT_META))


def run_jumia_inverters() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_inverters

    asyncio.run(_consume(fetch_inverters(), MERCHANT_META))


def run_jumia_solar_panels() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_solar_panels

    asyncio.run(_consume(fetch_solar_panels(), MERCHANT_META))


def run_jumia_solar_batteries() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_solar_batteries

    asyncio.run(_consume(fetch_solar_batteries(), MERCHANT_META))


def run_jumia_consoles() -> None:
    from scrapers.merchants.jumia import MERCHANT_META, fetch_consoles

    asyncio.run(_consume(fetch_consoles(), MERCHANT_META))


def run_kilimall_irons() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_irons

    asyncio.run(_consume(fetch_irons(), MERCHANT_META))


def run_kilimall_inverters() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_inverters

    asyncio.run(_consume(fetch_inverters(), MERCHANT_META))


def run_kilimall_solar_panels() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_solar_panels

    asyncio.run(_consume(fetch_solar_panels(), MERCHANT_META))


def run_kilimall_solar_batteries() -> None:
    from scrapers.merchants.kilimall import MERCHANT_META, fetch_solar_batteries

    asyncio.run(_consume(fetch_solar_batteries(), MERCHANT_META))


# Hotpoint — one fetch per leaf, all through the same merchant module.
def run_hotpoint_tvs() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_tvs
    asyncio.run(_consume(fetch_tvs(), MERCHANT_META))


def run_hotpoint_refrigerators() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_refrigerators
    asyncio.run(_consume(fetch_refrigerators(), MERCHANT_META))


def run_hotpoint_washers() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_washers_dryers
    asyncio.run(_consume(fetch_washers_dryers(), MERCHANT_META))


def run_hotpoint_cooking() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_cooking
    asyncio.run(_consume(fetch_cooking(), MERCHANT_META))


def run_hotpoint_audio() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_audio
    asyncio.run(_consume(fetch_audio(), MERCHANT_META))


def run_hotpoint_blenders() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_blenders
    asyncio.run(_consume(fetch_blenders(), MERCHANT_META))


def run_hotpoint_toasters() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_toasters
    asyncio.run(_consume(fetch_toasters(), MERCHANT_META))


def run_hotpoint_kettles() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_kettles
    asyncio.run(_consume(fetch_kettles(), MERCHANT_META))


def run_hotpoint_irons() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_irons
    asyncio.run(_consume(fetch_irons(), MERCHANT_META))


def run_hotpoint_inverters() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_inverters
    asyncio.run(_consume(fetch_inverters(), MERCHANT_META))


def run_hotpoint_solar_panels() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_solar_panels
    asyncio.run(_consume(fetch_solar_panels(), MERCHANT_META))


def run_hotpoint_solar_batteries() -> None:
    from scrapers.merchants.hotpoint import MERCHANT_META, fetch_solar_batteries
    asyncio.run(_consume(fetch_solar_batteries(), MERCHANT_META))


def _run_hotpoint_all() -> None:
    run_hotpoint_tvs()
    run_hotpoint_refrigerators()
    run_hotpoint_washers()
    run_hotpoint_cooking()
    run_hotpoint_audio()
    run_hotpoint_blenders()
    run_hotpoint_toasters()
    run_hotpoint_kettles()
    run_hotpoint_irons()
    # Solar categories excluded until Hotpoint restocks the vertical — their
    # /solar-*/ URLs return 200 but the listings are empty as of 2026-07-07.


# Avechi (WooCommerce)
def run_avechi_phones() -> None:
    from scrapers.merchants.avechi import MERCHANT_META, fetch_phones
    asyncio.run(_consume(fetch_phones(), MERCHANT_META))


def run_avechi_laptops() -> None:
    from scrapers.merchants.avechi import MERCHANT_META, fetch_laptops
    asyncio.run(_consume(fetch_laptops(), MERCHANT_META))


def run_avechi_tvs() -> None:
    from scrapers.merchants.avechi import MERCHANT_META, fetch_tvs
    asyncio.run(_consume(fetch_tvs(), MERCHANT_META))


def run_avechi_audio() -> None:
    from scrapers.merchants.avechi import MERCHANT_META, fetch_audio
    asyncio.run(_consume(fetch_audio(), MERCHANT_META))


def run_avechi_refrigerators() -> None:
    from scrapers.merchants.avechi import MERCHANT_META, fetch_refrigerators
    asyncio.run(_consume(fetch_refrigerators(), MERCHANT_META))


def run_avechi_cameras() -> None:
    from scrapers.merchants.avechi import MERCHANT_META, fetch_cameras
    asyncio.run(_consume(fetch_cameras(), MERCHANT_META))


def _run_avechi_all() -> None:
    run_avechi_phones()
    run_avechi_laptops()
    run_avechi_tvs()
    run_avechi_audio()
    run_avechi_refrigerators()
    run_avechi_cameras()


# iStore Kenya (Apple official reseller, WooCommerce)
def run_istore_phones() -> None:
    from scrapers.merchants.istore import MERCHANT_META, fetch_phones
    asyncio.run(_consume(fetch_phones(), MERCHANT_META))


def run_istore_laptops() -> None:
    from scrapers.merchants.istore import MERCHANT_META, fetch_laptops
    asyncio.run(_consume(fetch_laptops(), MERCHANT_META))


def _run_istore_all() -> None:
    run_istore_phones()
    run_istore_laptops()


# Gadget World (Computing-focused, WooCommerce)
def run_gadgetworld_laptops() -> None:
    from scrapers.merchants.gadget_world import MERCHANT_META, fetch_laptops
    asyncio.run(_consume(fetch_laptops(), MERCHANT_META))


def _run_gadgetworld_all() -> None:
    run_gadgetworld_laptops()


# Ramtons (Magento)
def run_ramtons_refrigerators() -> None:
    from scrapers.merchants.ramtons import MERCHANT_META, fetch_refrigerators
    asyncio.run(_consume(fetch_refrigerators(), MERCHANT_META))


def run_ramtons_washers() -> None:
    from scrapers.merchants.ramtons import MERCHANT_META, fetch_washers_dryers
    asyncio.run(_consume(fetch_washers_dryers(), MERCHANT_META))


def run_ramtons_cooking() -> None:
    from scrapers.merchants.ramtons import MERCHANT_META, fetch_cooking
    asyncio.run(_consume(fetch_cooking(), MERCHANT_META))


def run_ramtons_blenders() -> None:
    from scrapers.merchants.ramtons import MERCHANT_META, fetch_blenders
    asyncio.run(_consume(fetch_blenders(), MERCHANT_META))


def run_ramtons_toasters() -> None:
    from scrapers.merchants.ramtons import MERCHANT_META, fetch_toasters
    asyncio.run(_consume(fetch_toasters(), MERCHANT_META))


def run_ramtons_kettles() -> None:
    from scrapers.merchants.ramtons import MERCHANT_META, fetch_kettles
    asyncio.run(_consume(fetch_kettles(), MERCHANT_META))


def run_ramtons_irons() -> None:
    from scrapers.merchants.ramtons import MERCHANT_META, fetch_irons
    asyncio.run(_consume(fetch_irons(), MERCHANT_META))


def _run_ramtons_all() -> None:
    run_ramtons_refrigerators()
    run_ramtons_washers()
    run_ramtons_cooking()
    run_ramtons_blenders()
    run_ramtons_toasters()
    run_ramtons_kettles()
    run_ramtons_irons()


# Masoko (Safaricom's electronics shop — Next.js + Magento)
def run_masoko_phones() -> None:
    from scrapers.merchants.masoko import MERCHANT_META, fetch_phones
    asyncio.run(_consume(fetch_phones(), MERCHANT_META))


def run_masoko_tablets() -> None:
    from scrapers.merchants.masoko import MERCHANT_META, fetch_tablets
    asyncio.run(_consume(fetch_tablets(), MERCHANT_META))


def run_masoko_laptops() -> None:
    from scrapers.merchants.masoko import MERCHANT_META, fetch_laptops
    asyncio.run(_consume(fetch_laptops(), MERCHANT_META))


def run_masoko_tvs() -> None:
    from scrapers.merchants.masoko import MERCHANT_META, fetch_tvs
    asyncio.run(_consume(fetch_tvs(), MERCHANT_META))


def run_masoko_audio() -> None:
    from scrapers.merchants.masoko import MERCHANT_META, fetch_audio
    asyncio.run(_consume(fetch_audio(), MERCHANT_META))


def _run_masoko_all() -> None:
    run_masoko_phones()
    run_masoko_tablets()
    run_masoko_laptops()
    run_masoko_tvs()
    run_masoko_audio()


# Naivas (Cloudflare-shielded, uses CffiPoliteClient)
def run_naivas_tvs() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_tvs
    asyncio.run(_consume(fetch_tvs(), MERCHANT_META))


def run_naivas_refrigerators() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_refrigerators
    asyncio.run(_consume(fetch_refrigerators(), MERCHANT_META))


def run_naivas_freezers() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_freezers
    asyncio.run(_consume(fetch_freezers(), MERCHANT_META))


def run_naivas_cooking() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_cooking
    asyncio.run(_consume(fetch_cooking(), MERCHANT_META))


def run_naivas_blenders() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_blenders
    asyncio.run(_consume(fetch_blenders(), MERCHANT_META))


def run_naivas_kettles() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_kettles
    asyncio.run(_consume(fetch_kettles(), MERCHANT_META))


def run_naivas_toasters() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_toasters
    asyncio.run(_consume(fetch_toasters(), MERCHANT_META))


def run_naivas_irons() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_irons
    asyncio.run(_consume(fetch_irons(), MERCHANT_META))


def run_naivas_audio() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_audio
    asyncio.run(_consume(fetch_audio(), MERCHANT_META))


def run_naivas_water_dispensers() -> None:
    from scrapers.merchants.naivas import MERCHANT_META, fetch_water_dispensers
    asyncio.run(_consume(fetch_water_dispensers(), MERCHANT_META))


def _run_naivas_all() -> None:
    run_naivas_tvs()
    run_naivas_refrigerators()
    run_naivas_freezers()
    run_naivas_cooking()
    run_naivas_blenders()
    run_naivas_kettles()
    run_naivas_toasters()
    run_naivas_irons()
    run_naivas_audio()
    run_naivas_water_dispensers()


# Phone Place Kenya (Cloudflare-shielded, uses CffiPoliteClient)
def run_phoneplace_phones() -> None:
    from scrapers.merchants.phone_place import MERCHANT_META, fetch_phones
    asyncio.run(_consume(fetch_phones(), MERCHANT_META))


def run_phoneplace_laptops() -> None:
    from scrapers.merchants.phone_place import MERCHANT_META, fetch_laptops
    asyncio.run(_consume(fetch_laptops(), MERCHANT_META))


def run_phoneplace_audio() -> None:
    from scrapers.merchants.phone_place import MERCHANT_META, fetch_audio
    asyncio.run(_consume(fetch_audio(), MERCHANT_META))


def run_phoneplace_cameras() -> None:
    from scrapers.merchants.phone_place import MERCHANT_META, fetch_cameras
    asyncio.run(_consume(fetch_cameras(), MERCHANT_META))


def run_phoneplace_accessories() -> None:
    from scrapers.merchants.phone_place import MERCHANT_META, fetch_accessories
    asyncio.run(_consume(fetch_accessories(), MERCHANT_META))


def run_phoneplace_console_accessories() -> None:
    from scrapers.merchants.phone_place import MERCHANT_META, fetch_console_accessories
    asyncio.run(_consume(fetch_console_accessories(), MERCHANT_META))


def run_phoneplace_consoles() -> None:
    from scrapers.merchants.phone_place import MERCHANT_META, fetch_consoles
    asyncio.run(_consume(fetch_consoles(), MERCHANT_META))


def _run_phoneplace_all() -> None:
    run_phoneplace_phones()
    run_phoneplace_laptops()
    run_phoneplace_audio()
    run_phoneplace_cameras()
    run_phoneplace_accessories()
    run_phoneplace_console_accessories()
    # phoneplace-consoles runs from the cross-merchant `all-consoles`
    # matrix leg (with jumia-consoles) — omitted here to avoid scraping
    # the same URL twice per cron cycle.


# Phones Store Kenya (phonesstorekenya.com)
def run_phonesstore_phones() -> None:
    from scrapers.merchants.phones_store import MERCHANT_META, fetch_phones
    asyncio.run(_consume(fetch_phones(), MERCHANT_META))


def run_phonesstore_tablets() -> None:
    from scrapers.merchants.phones_store import MERCHANT_META, fetch_tablets
    asyncio.run(_consume(fetch_tablets(), MERCHANT_META))


def run_phonesstore_laptops() -> None:
    from scrapers.merchants.phones_store import MERCHANT_META, fetch_laptops
    asyncio.run(_consume(fetch_laptops(), MERCHANT_META))


def run_phonesstore_audio() -> None:
    from scrapers.merchants.phones_store import MERCHANT_META, fetch_audio
    asyncio.run(_consume(fetch_audio(), MERCHANT_META))


def run_phonesstore_cameras() -> None:
    from scrapers.merchants.phones_store import MERCHANT_META, fetch_cameras
    asyncio.run(_consume(fetch_cameras(), MERCHANT_META))


def run_phonesstore_accessories() -> None:
    from scrapers.merchants.phones_store import MERCHANT_META, fetch_accessories
    asyncio.run(_consume(fetch_accessories(), MERCHANT_META))


def run_phonesstore_console_accessories() -> None:
    from scrapers.merchants.phones_store import MERCHANT_META, fetch_console_accessories
    asyncio.run(_consume(fetch_console_accessories(), MERCHANT_META))


def run_phonesstore_gaming() -> None:
    from scrapers.merchants.phones_store import MERCHANT_META, fetch_gaming
    asyncio.run(_consume(fetch_gaming(), MERCHANT_META))


def run_phonesstore() -> None:
    """Single-call full-catalog scrape via Store API. Replaces the per-
    category invocation pattern below — the Store API returns every
    product in one paginated feed, so calling fetch_all N times to
    filter by category is just N× the API traffic."""
    from scrapers.merchants.phones_store import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


def _run_phonesstore_all() -> None:
    # Kept as the fallback that all-phonesstore matrix leg calls into.
    # Just runs the single-call full-catalog path.
    run_phonesstore()


# QuickMart (session-gated, single /electronics feed → matcher routes by prodcat_id + title)
def run_quickmart_electronics() -> None:
    from scrapers.merchants.quickmart import MERCHANT_META, fetch_electronics
    asyncio.run(_consume(fetch_electronics(), MERCHANT_META))


def _run_quickmart_all() -> None:
    run_quickmart_electronics()


# Carrefour KE (MAF Next.js storefront, RSC payload parsed for structured products)
def run_carrefour_electronics() -> None:
    from scrapers.merchants.carrefour import MERCHANT_META, fetch_electronics
    asyncio.run(_consume(fetch_electronics(), MERCHANT_META))


def _run_carrefour_all() -> None:
    run_carrefour_electronics()


# Xiaomi Kenya (customised WooCommerce, single /shop/ feed → matcher routes by product_cat class)
def run_xiaomi_all() -> None:
    from scrapers.merchants.xiaomi import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


def _run_xiaomi_all() -> None:
    run_xiaomi_all()


# MyBigOrder (Kenyan multi-vendor marketplace, one URL per subcategory + two
# mixed appliance buckets routed by title)
def run_mybigorder_all() -> None:
    from scrapers.merchants.mybigorder import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


def _run_mybigorder_all() -> None:
    run_mybigorder_all()


# WC Store API merchants — use shared scrapers/common/wc_store_api.py.
# All full-catalog scrapers so they opt into the zero-yield guard.
# run_finetech removed 2026-08-21 — finetech.co.ke is NXDOMAIN (domain
# lapsed). See scrapers/config/wc_merchants.py for the full rationale.
def run_techstore() -> None:
    from scrapers.merchants.techstore import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


def run_armco() -> None:
    from scrapers.merchants.armco import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


def run_solarshop() -> None:
    from scrapers.merchants.solarshop import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


def run_newmatic() -> None:
    from scrapers.merchants.newmatic import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


def run_patabay() -> None:
    from scrapers.merchants.patabay import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


def run_pricepoint() -> None:
    from scrapers.merchants.pricepoint import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


# audiocom-ke deprecated 2026-09-29: escalated past playwright-stealth, the
# top of this codebase's client_type ladder (grep `client_type ==` in
# scrapers/common/*.py — nothing stronger exists). PR #54 flipped it cffi ->
# playwright-stealth on landing after cffi started getting curl_cffi's own
# RetryError[HTTPError] (2026-09-19/20). Every scheduled run since has
# logged `[wc-store] audiocom-ke page1 GET failed: RetryError: RetryError
# [<Future ... raised RuntimeError>]` (runs 36296761229, 36335102161,
# 36381606232, 36473787803, 2026-09-27 05:17 -> 2026-09-28 19:39) — the same
# RuntimeError PlaywrightPoliteClient.get raises only when a real navigation
# response still shows an unresolved JS-refresh or Cloudflare challenge
# (scrapers/common/base.py:153/166), meaning stealth Chromium is getting a
# response but the challenge survives it. The merchant's own health-job
# readout (job 109141241052) shows last successful scrape 2026-09-16 18:21
# UTC — 291h / 12+ days stale, with zero green runs on any client_type since.
# Identical failure signature and same top-of-ladder exhaustion as
# smartdevices-ke and eamobitech-ke (both deprecated 2026-09-15/26, see
# OPERATIONS.md §8o-8r). 15 listings on record; pro-audio catalog is a niche
# already thin on this site and not load-bearing for any category page.
# scrapers/merchants/audiocom.py deleted along with this entry.
def run_solarstore() -> None:
    from scrapers.merchants.solarstore import MERCHANT_META, fetch_all
    asyncio.run(_consume(fetch_all(), MERCHANT_META, check_yield=True))


def _run_all() -> None:
    run_jumia_phones()
    run_kilimall_phones()
    run_jumia_tablets()
    run_kilimall_tablets()
    run_jumia_laptops()
    run_kilimall_laptops()
    run_jumia_tvs()
    run_kilimall_tvs()
    run_jumia_refrigerators()
    run_kilimall_refrigerators()
    run_jumia_washers()
    run_kilimall_washers()
    run_jumia_cooking()
    run_kilimall_cooking()
    run_jumia_audio()
    run_kilimall_audio()
    run_jumia_cameras()
    run_kilimall_cameras()
    run_jumia_blenders()
    run_kilimall_blenders()
    run_jumia_toasters()
    run_kilimall_toasters()
    run_jumia_kettles()
    run_kilimall_kettles()
    run_jumia_irons()
    run_kilimall_irons()
    run_jumia_inverters()
    run_kilimall_inverters()
    run_jumia_solar_panels()
    run_kilimall_solar_panels()
    run_jumia_solar_batteries()
    run_kilimall_solar_batteries()
    _run_hotpoint_all()
    _run_avechi_all()
    _run_istore_all()
    _run_gadgetworld_all()
    _run_ramtons_all()
    _run_masoko_all()
    _run_naivas_all()
    _run_phoneplace_all()
    _run_phonesstore_all()
    _run_quickmart_all()
    _run_carrefour_all()
    _run_xiaomi_all()
    _run_mybigorder_all()


TARGETS = {
    "jumia-phones": run_jumia_phones,
    "kilimall-phones": run_kilimall_phones,
    "jumia-laptops": run_jumia_laptops,
    "kilimall-laptops": run_kilimall_laptops,
    "jumia-tvs": run_jumia_tvs,
    "kilimall-tvs": run_kilimall_tvs,
    "jumia-refrigerators": run_jumia_refrigerators,
    "kilimall-refrigerators": run_kilimall_refrigerators,
    "jumia-washers": run_jumia_washers,
    "kilimall-washers": run_kilimall_washers,
    "jumia-cooking": run_jumia_cooking,
    "kilimall-cooking": run_kilimall_cooking,
    "jumia-audio": run_jumia_audio,
    "kilimall-audio": run_kilimall_audio,
    "jumia-cameras": run_jumia_cameras,
    "kilimall-cameras": run_kilimall_cameras,
    "jumia-blenders": run_jumia_blenders,
    "kilimall-blenders": run_kilimall_blenders,
    "jumia-toasters": run_jumia_toasters,
    "kilimall-toasters": run_kilimall_toasters,
    "jumia-kettles": run_jumia_kettles,
    "kilimall-kettles": run_kilimall_kettles,
    "jumia-irons": run_jumia_irons,
    "kilimall-irons": run_kilimall_irons,
    "all-phones": lambda: (run_jumia_phones(), run_kilimall_phones()),
    "jumia-tablets": run_jumia_tablets,
    "kilimall-tablets": run_kilimall_tablets,
    "all-tablets": lambda: (run_jumia_tablets(), run_kilimall_tablets()),
    "all-laptops": lambda: (run_jumia_laptops(), run_kilimall_laptops()),
    "all-tvs": lambda: (run_jumia_tvs(), run_kilimall_tvs()),
    "all-refrigerators": lambda: (run_jumia_refrigerators(), run_kilimall_refrigerators()),
    "all-washers": lambda: (run_jumia_washers(), run_kilimall_washers()),
    "all-cooking": lambda: (run_jumia_cooking(), run_kilimall_cooking()),
    "all-audio": lambda: (run_jumia_audio(), run_kilimall_audio()),
    "all-cameras": lambda: (run_jumia_cameras(), run_kilimall_cameras()),
    "all-blenders": lambda: (run_jumia_blenders(), run_kilimall_blenders()),
    "all-toasters": lambda: (run_jumia_toasters(), run_kilimall_toasters()),
    "all-kettles": lambda: (run_jumia_kettles(), run_kilimall_kettles()),
    "all-irons": lambda: (run_jumia_irons(), run_kilimall_irons()),
    "jumia-inverters": run_jumia_inverters,
    "kilimall-inverters": run_kilimall_inverters,
    "jumia-solar-panels": run_jumia_solar_panels,
    "kilimall-solar-panels": run_kilimall_solar_panels,
    "jumia-solar-batteries": run_jumia_solar_batteries,
    "kilimall-solar-batteries": run_kilimall_solar_batteries,
    # Hotpoint solar categories return empty as of 2026-07-07 — Jumia +
    # Kilimall only for now. Add hotpoint back once they restock (their
    # fetch_inverters/solar_panels/solar_batteries fns are still wired).
    "all-inverters": lambda: (
        run_jumia_inverters(),
        run_kilimall_inverters(),
    ),
    "all-solar-panels": lambda: (
        run_jumia_solar_panels(),
        run_kilimall_solar_panels(),
    ),
    "all-solar-batteries": lambda: (
        run_jumia_solar_batteries(),
        run_kilimall_solar_batteries(),
    ),
    # Gaming consoles (PS5 / Xbox Series / Nintendo Switch). Jumia +
    # phoneplace are the two sources with real console SKUs findable at
    # scale today; phoneshop's console URL is scraped as part of its own
    # wc-phoneshop-ke leg via `console_urls` in the WC config. Kilimall
    # has no console category URL; Hotpoint doesn't sell consoles.
    "jumia-consoles": run_jumia_consoles,
    "all-consoles": lambda: (
        run_jumia_consoles(),
        run_phoneplace_consoles(),
    ),
    "hotpoint-tvs": run_hotpoint_tvs,
    "hotpoint-refrigerators": run_hotpoint_refrigerators,
    "hotpoint-washers": run_hotpoint_washers,
    "hotpoint-cooking": run_hotpoint_cooking,
    "hotpoint-audio": run_hotpoint_audio,
    "hotpoint-blenders": run_hotpoint_blenders,
    "hotpoint-toasters": run_hotpoint_toasters,
    "hotpoint-kettles": run_hotpoint_kettles,
    "hotpoint-irons": run_hotpoint_irons,
    "hotpoint-inverters": run_hotpoint_inverters,
    "hotpoint-solar-panels": run_hotpoint_solar_panels,
    "hotpoint-solar-batteries": run_hotpoint_solar_batteries,
    "all-hotpoint": _run_hotpoint_all,
    "avechi-phones": run_avechi_phones,
    "avechi-laptops": run_avechi_laptops,
    "avechi-tvs": run_avechi_tvs,
    "avechi-audio": run_avechi_audio,
    "avechi-refrigerators": run_avechi_refrigerators,
    "avechi-cameras": run_avechi_cameras,
    "all-avechi": _run_avechi_all,
    "istore-phones": run_istore_phones,
    "istore-laptops": run_istore_laptops,
    "all-istore": _run_istore_all,
    "gadgetworld-laptops": run_gadgetworld_laptops,
    "all-gadgetworld": _run_gadgetworld_all,
    "ramtons-refrigerators": run_ramtons_refrigerators,
    "ramtons-washers": run_ramtons_washers,
    "ramtons-cooking": run_ramtons_cooking,
    "ramtons-blenders": run_ramtons_blenders,
    "ramtons-toasters": run_ramtons_toasters,
    "ramtons-kettles": run_ramtons_kettles,
    "ramtons-irons": run_ramtons_irons,
    "all-ramtons": _run_ramtons_all,
    "masoko-phones": run_masoko_phones,
    "masoko-tablets": run_masoko_tablets,
    "masoko-laptops": run_masoko_laptops,
    "masoko-tvs": run_masoko_tvs,
    "masoko-audio": run_masoko_audio,
    "all-masoko": _run_masoko_all,
    "naivas-tvs": run_naivas_tvs,
    "naivas-refrigerators": run_naivas_refrigerators,
    "naivas-freezers": run_naivas_freezers,
    "naivas-cooking": run_naivas_cooking,
    "naivas-blenders": run_naivas_blenders,
    "naivas-kettles": run_naivas_kettles,
    "naivas-toasters": run_naivas_toasters,
    "naivas-irons": run_naivas_irons,
    "naivas-audio": run_naivas_audio,
    "naivas-water-dispensers": run_naivas_water_dispensers,
    "all-naivas": _run_naivas_all,
    "phoneplace-phones": run_phoneplace_phones,
    "phoneplace-laptops": run_phoneplace_laptops,
    "phoneplace-audio": run_phoneplace_audio,
    "phoneplace-cameras": run_phoneplace_cameras,
    "phoneplace-accessories": run_phoneplace_accessories,
    "phoneplace-console-accessories": run_phoneplace_console_accessories,
    "phoneplace-consoles": run_phoneplace_consoles,
    "all-phoneplace": _run_phoneplace_all,
    "phonesstore-phones": run_phonesstore_phones,
    "phonesstore-tablets": run_phonesstore_tablets,
    "phonesstore-laptops": run_phonesstore_laptops,
    "phonesstore-audio": run_phonesstore_audio,
    "phonesstore-cameras": run_phonesstore_cameras,
    "phonesstore-accessories": run_phonesstore_accessories,
    "phonesstore-console-accessories": run_phonesstore_console_accessories,
    "phonesstore-gaming": run_phonesstore_gaming,
    "all-phonesstore": _run_phonesstore_all,
    "phonesstore-ke": run_phonesstore,  # Store API path — single leg
    "quickmart-electronics": run_quickmart_electronics,
    "all-quickmart": _run_quickmart_all,
    "carrefour-electronics": run_carrefour_electronics,
    "all-carrefour": _run_carrefour_all,
    "xiaomi-all": run_xiaomi_all,
    "all-xiaomi": _run_xiaomi_all,
    "mybigorder-all": run_mybigorder_all,
    "all-mybigorder": _run_mybigorder_all,
    # WC Store API merchants (see run_techstore etc. above)
    "techstore-ke": run_techstore,
    "armco-ke": run_armco,
    "solarshop-ke": run_solarshop,
    "newmatic-ke": run_newmatic,
    "patabay-ke": run_patabay,
    "pricepoint-ke": run_pricepoint,
    "solarstore-ke": run_solarstore,
    "all": _run_all,
}


# WooCommerce batch — one runner per config-driven merchant. See
# scrapers/config/wc_merchants.py for the merchant list; adding a merchant
# is a config-only change. Job names are `wc-<merchant-slug>` and `all-wc`.
def run_wc_merchant(merchant_slug: str) -> None:
    from scrapers.config.wc_merchants import WC_MERCHANTS
    from scrapers.merchants.wc_batch import fetch_all_leaves

    cfg = WC_MERCHANTS[merchant_slug]
    # WC batch is a full-catalog scrape (fetch_all_leaves streams every leaf
    # URL in one _consume call), so opt into the zero-yield guard. Legs
    # producing 0 rows are almost always the site-rebuild failure mode we
    # saw for finetech/techstore/newmatic/phonesstore etc.
    asyncio.run(_consume(fetch_all_leaves(merchant_slug), cfg["meta"], check_yield=True))


def _run_all_wc() -> None:
    from scrapers.config.wc_merchants import WC_MERCHANTS

    for slug in WC_MERCHANTS:
        run_wc_merchant(slug)


# Register `wc-<merchant>` targets programmatically from the config so we
# don't hand-maintain 14 entries. `slug=slug` in the lambda freezes the loop
# variable per iteration (classic closure trap otherwise).
from scrapers.config.wc_merchants import WC_MERCHANTS as _WC_MERCHANTS  # noqa: E402

for _slug in _WC_MERCHANTS:
    TARGETS[f"wc-{_slug}"] = (lambda slug=_slug: run_wc_merchant(slug))
TARGETS["all-wc"] = _run_all_wc


# Shopify batch — same pattern, driven by scrapers/config/shopify_merchants.py.
def run_shopify_merchant(merchant_slug: str) -> None:
    from scrapers.config.shopify_merchants import SHOPIFY_MERCHANTS
    from scrapers.merchants.shopify_batch import fetch_all

    cfg = SHOPIFY_MERCHANTS[merchant_slug]
    # Shopify batch is a full-catalog scrape per merchant — opt into guard.
    asyncio.run(_consume(fetch_all(merchant_slug), cfg["meta"], check_yield=True))


def _run_all_shopify() -> None:
    from scrapers.config.shopify_merchants import SHOPIFY_MERCHANTS

    # Continue past one merchant's ScraperYieldTooLow (a single Shopify
    # store being down or bot-blocked shouldn't kill the other N-1 legs
    # in the batch). Re-raise at the end if any leg failed so the CI
    # matrix job still reports failure and the Telegram alert fires.
    failures: list[tuple[str, Exception]] = []
    for slug in SHOPIFY_MERCHANTS:
        try:
            run_shopify_merchant(slug)
        except ScraperYieldTooLow as exc:
            print(f"[shopify] {slug} yield check failed; continuing to next merchant: {exc}")
            failures.append((slug, exc))
    if failures:
        summary = ", ".join(f"{slug}" for slug, _ in failures)
        raise ScraperYieldTooLow(
            f"all-shopify: {len(failures)} merchant(s) failed the yield check "
            f"after finishing the batch — {summary}"
        )


from scrapers.config.shopify_merchants import SHOPIFY_MERCHANTS as _SHOPIFY_MERCHANTS  # noqa: E402

for _slug in _SHOPIFY_MERCHANTS:
    TARGETS[f"shopify-{_slug}"] = (lambda slug=_slug: run_shopify_merchant(slug))
TARGETS["all-shopify"] = _run_all_shopify


if __name__ == "__main__":
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else "jumia-phones"
    fn = TARGETS.get(target)
    if not fn:
        raise SystemExit(f"Unknown scrape target: {target}. Options: {', '.join(TARGETS)}")
    fn()
