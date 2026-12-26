# PriceKenya — working notes for Claude

Kenyan price-comparison site. FastAPI + SQLModel + Jinja/HTMX, Postgres on
Render, scrapers driven by a GitHub Actions cron. `CONTEXT.md` is the *why*
behind every decision and carries the dated operations log (§8ah onwards).

## Read this before touching the database

`.env` sets `DATABASE_URL` to the **production** Render Postgres. There is
no local SQLite in normal use — `db.session.engine` resolves straight to
prod, and the `pricekenya.db` file in the repo root is a 0-byte leftover.

So any command that opens a session writes to live data. `python -m
seed.load` once put 9 demo listings and 279 fabricated price-history rows
into production this way; they had to be deleted by id afterwards. A
`PreToolUse` hook now blocks the worst offenders, but the hook is a net,
not a licence — print `db.session.engine.url` and check the target before
running anything DB-adjacent.

`pytest` is safe; its fixtures use their own DB. **Expect
`tests/test_sitemap_cache.py::test_response_has_product_urls_and_lastmod`
to fail locally** — it needs CI's seeded DB. That is pre-existing and is
*not* a reason to seed anything.

## Verifying work

CI is `ruff check .` then `pytest -q`. Reproduce locally with the venv:

```
.venv/bin/python -m ruff check .
.venv/bin/python -m pytest -q      # expect the one failure above
```

Current baseline is 650 passing.

## Scrapers

Two paths, and picking the right one matters more than any other choice here:

- **WC Store API** (`scrapers/common/wc_store_api.py`) — preferred. Hits
  `/wp-json/wc/store/v1/products`, returns structured JSON, and survives
  theme rebuilds. One module per merchant in `scrapers/merchants/`,
  registered in `scrapers/ingest.py` TARGETS.
- **WooCommerce HTML** (`scrapers/common/woocommerce.py`) — config-driven
  from `scrapers/config/wc_merchants.py`, no module needed, but breaks on
  every frontend rebuild.

When an HTML scraper returns `200` with no WooCommerce markup, **check the
Store API before concluding the site migrated away from WooCommerce**. That
one check would have saved ~20 scheduled windows on `armco-ke`.

A merchant's matrix target lives in `.github/workflows/scrape.yml`. Browser
clients must also be added to the chromium install `if:` or the leg fails on
a missing executable. After moving a merchant between paths, confirm
`scrapers.coverage.classify()` still returns `ACTIVE` — a half-done move
reclassifies a live merchant as `DEPRECATED` and the stale guard goes quiet.

## Fixing a failing scrape

Use the **`scraper-triage`** skill. It holds the procedure and
`references/signatures.md` maps log signatures to causes. The two rules that
matter: fetch the site before theorising, and verify a fix by dry-running it
rather than reasoning about it.

## Running the triage agent

`.github/workflows/triage.yml` needs one Claude credential, either:

- `CLAUDE_CODE_OAUTH_TOKEN` — runs on an existing Claude Pro/Max
  subscription rather than metered API credits. Generate with
  `claude setup-token`, then `gh secret set CLAUDE_CODE_OAUTH_TOKEN`.
- `ANTHROPIC_API_KEY` — metered per token. `gh secret set ANTHROPIC_API_KEY`.

Prefer the subscription if there is one; the agent's cost profile is
otherwise real (it reads CI logs and fetches merchant pages, so the
context grows). `--model` in that workflow is the main cost lever if you
go the metered route.

## Shipping a fix

Label the PR `autofix` and include a TRIAGE block (`.github/TRIAGE.md`).
That routes it through the `scraper-fixes` environment for human approval.
**Never merge a scraper fix yourself**, and never deprecate a merchant or
edit `seed/categories.py` without asking — the first deletes a revenue
source, the second affects the whole site.

Keep PR branches current; a branch behind `main` cannot merge under strict
checks, and the gate will not update it for you.

## House style

Comments explain *why*, with the date and the evidence, because this repo's
scraper decisions are only legible in hindsight — read a few in
`wc_merchants.py` before writing your own. Operations findings go in
`CONTEXT.md` as the next `§8`-lettered section, in order, before
`## 9. Roadmap`.
