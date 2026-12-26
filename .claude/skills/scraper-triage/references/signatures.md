# Failure signatures → causes

Every row here was paid for by at least one scheduled pass. Match the log
line first, then act. Where a row says "test before escalating", the test
is not optional — it is the row's whole point.

## Quick index

| What the log says | Almost certainly |
|---|---|
| `RetryError[HTTPStatusError]` on plain httpx, every leaf, no HTML | TLS fingerprint block → `cffi` |
| `RetryError[HTTPError]` under `cffi` | cffi rejected → maybe `playwright-stealth` (test first) |
| `RetryError[Timeout]` / `ConnectError`, every leaf | Network-layer drop (LiteSpeed-style) → usually terminal |
| `RetryError[DNSError]` | Domain may be gone → `dig` before believing it |
| `status 200`, zero cards, no `woocommerce` markup | **Frontend rebuild → check the Store API** |
| `status 200`, body = `Account Suspended` / `Website Suspended` | Hosting gone → propose deprecation |
| `status 522` | Cloudflare cannot reach origin → not a client problem |
| `Attention Required! \| Cloudflare` (403) | Hard WAF deny → a browser will not help |
| `Just a moment...` | Interactive challenge → `playwright-stealth` can clear this |
| cards matched but zero extracted | Selector drift → widen the diagnostic, read the markup |
| `ScraperYieldTooLow` with **no** preceding print | Scraper lacks a page-1 diagnostic → add one first |

## The rows that trip people up

### `200` + zero cards + no WooCommerce markup → check the Store API

**Do not conclude "migrated off WooCommerce".** This is the single most
expensive mistake in this repo's history: `armco-ke` logged this exact
signature every run from 2026-09-29 and ~20 consecutive passes widened the
diagnostic snippet instead of making one request.

The cause was a **Svelte frontend** on an unchanged WooCommerce backend.
The tell is `wp-content` still appearing in the HTML and card classes
carrying a framework hash (`svelte-<hash>`, or `__NEXT_DATA__`, `id="root"`).

Always try, before any other conclusion:

```
curl -sL -A "$UA" -D- -o /dev/null \
  "https://<host>/wp-json/wc/store/v1/products?per_page=1"
```

A `200` with `X-WP-Total` means the catalog is fully available and the fix
is a move to `scrapers/common/wc_store_api.py`, not a `client_type` change.
That path also survives future theme rebuilds, which the HTML path does not.

Migrating a merchant off the config path:
1. add `scrapers/merchants/<name>.py` modelled on `techstore.py`
2. add `run_<name>()` and register it in `scrapers/ingest.py` TARGETS
3. remove the entry from `scrapers/config/wc_merchants.py`, leaving a dated comment
4. rename the matrix target in `scrape.yml` (`wc-foo-ke` → `foo-ke`)
5. if it was a browser client, drop it from the chromium install `if:`
6. confirm `scrapers.coverage.classify()` still returns `ACTIVE` — a
   half-done move silently reclassifies a live merchant as `DEPRECATED`
   and the stale guard stops reporting it

### `Attention Required!` → do not reach for playwright-stealth

That page is Cloudflare's **firewall deny**, not a challenge. On
`xiaomi-ke` (2026-12-26) it returned 403 for a residential IP *and* for
real headless Chromium with a Chrome UA. A browser does not help.

Distinguish it from `Just a moment...`, which *is* an interactive
challenge and which `playwright-stealth` does clear (`megatech-ke`,
`housewife-ke`). The literal page title is the discriminator.

Before proposing any escalation to `playwright-stealth`, test it:

```
python - <<'EOF'
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(user_agent="Mozilla/5.0 ... Chrome/131.0.0.0 Safari/537.36")
    r = pg.goto("https://<host>/", timeout=45000, wait_until="domcontentloaded")
    print(r.status, pg.title())
    b.close()
EOF
```

Still 403 → escalation is futile. Say so, and do not spend the runner
minutes. `playwright-stealth` is already the strongest client available;
there is nothing above it.

### `522` → the origin, not the client

Cloudflare returning 522 means *Cloudflare* could not reach the origin.
It is not an IP-reputation signal and no `client_type` addresses it.
`solarshop-ke` showed 522 on every leaf from GitHub while serving fine
from a residential IP; its category pages are ~1MB each, so the working
theory is the origin timing out on cold builds while the edge serves
everyone else a warm copy. The Store API, being far lighter, is the
reasonable thing to try — but label it unverified, because it cannot be
tested from a GitHub IP.

### `DNSError` → confirm with dig, and prefer transience

`jojabo-ke` logged `DNSError` on every leaf for 4 consecutive runs
(§8ax), which reads as a dead domain. It was not: the domain resolved
fine, and the next runs were back to `HTTPError`. Always:

```
dig +short <host> @8.8.8.8 ; dig +short <host> @1.1.1.1
```

NXDOMAIN at both is the bar for proposing deprecation. Anything else means
transient resolver trouble — wait a pass. `finetech-ke` is the real article.

### `Account Suspended` → deprecation, and it is a human's call

A genuine `200` whose body is a cPanel/host placeholder. Confirm the whole
domain redirects there (including `/wp-json`) and that it reproduces off a
residential IP, so it is not IP-scoped. Needs several consecutive runs:
`pixels-ke` 4/4, `fivestar-ke` 6/6. Then **propose** — never deprecate
unilaterally.

### `ScraperYieldTooLow` with no diagnostic → add the diagnostic first

Some scrapers return silently on a 4xx or an empty parse, so a block is
indistinguishable from an empty catalog. Do not guess a `client_type` with
no visibility. Add the page-1 prints (`fetch_wc_store_catalog` is the
reference) and let the next run show the real signature. `xiaomi-ke` needed
exactly this before anything else could be said about it.

## Client escalation ladder

`polite` (plain httpx) → `cffi` (Chrome TLS impersonation) → `playwright`
→ `playwright-stealth`. Nothing above the last one. A merchant that is
still blocked on `playwright-stealth` is a deprecation conversation, not
an escalation one (`smartdevices-ke`, `eamobitech-ke`, `audiocom-ke`).

Adding a browser client also requires adding the matrix target to the
chromium install `if:` in `scrape.yml`, or the leg fails on a missing
executable.

## Diagnostics currently in place

`scrapers/common/woocommerce.py` prints a page-1 GET failure (with the
tenacity `RetryError` unwrapped to the real exception), a zero-cards body
head at 2000 chars, and a "matched but zero extracted" card head at 4000
chars plus a probe for any element whose class contains `price`. If a
snippet still truncates before the answer, widening it is a legitimate
observability-only PR.

## Known-noisy legs

`phonesstore-ke` and `wc-nairobilaptops-ke` each fail roughly one run in
six and recover unaided. One red run is not a pattern. Two consecutive is.
