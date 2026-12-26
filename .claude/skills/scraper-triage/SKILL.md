---
name: scraper-triage
description: Diagnose and fix failing PriceKenya merchant scrapers. Use when a scrape matrix leg is red, a merchant has gone stale in the DB, the health job fails, or a scraper yields zero listings. Covers reading the failure signature from CI logs, classifying it against known causes, verifying a fix before proposing it, and opening one approval-gated PR per merchant.
---

# Scraper triage

A merchant leg has failed. Your job is to find out *why*, prove a fix,
and leave exactly one approval-gated PR behind. Not to merge anything.

Read `references/signatures.md` for the signature table — it maps what the
log says to what is actually wrong. Most of this work is matching against
it, and the table is the accumulated result of ~30 previous passes.

## The two rules that matter most

These exist because ignoring them has cost real months on this repo.

**1. Fetch the site before you theorise.** You run on a GitHub Actions
runner with ordinary internet access. Previous triage passes ran in a
sandbox with no egress and could only infer from matrix colour, which is
why `armco-ke` sat broken for ~20 scheduled windows while the answer was
a single `curl` to `/wp-json/wc/store/v1/products`. `curl`, `dig` and a
real headless browser are all available. Use them. An inference you could
have checked in one request is not a diagnosis.

**2. Verify before proposing.** A fix you have not executed is reasoning,
not a fix. Dry-run it and report the listing count:

```
python - <<'EOF'
import asyncio
from scrapers.merchants.<module> import fetch_all
async def main():
    rows = [r async for r in fetch_all()]
    print(f"{len(rows)} listings")
    print(f"unique urls: {len({r.url for r in rows})}")
    print(f"implausible prices: {sum(1 for r in rows if not (0 < r.price_kes <= 20_000_000))}")
asyncio.run(main())
EOF
```

If you genuinely cannot verify (e.g. a Cloudflare 522 that only appears
from GitHub IPs), say so plainly in the PR's `verified:` field. Do not
dress reasoning up as evidence. `armco-ke` (verified, 396 listings) and
`solarshop-ke` (unverifiable) shipped together and needed different
scrutiny from the reviewer.

## Never touch the database

`.env` points `DATABASE_URL` at **production** Render Postgres. There is
no local SQLite fallback. Any command that opens a session writes to live
data — `python -m seed.load` once inserted 9 demo listings and 279
fabricated price-history rows into production that way.

Never run `seed.load`, `scrapers.ingest <target>`, or anything under
`scripts/` that writes. `pytest` is safe: its fixtures use their own DB.
Expect `tests/test_sitemap_cache.py::test_response_has_product_urls_and_lastmod`
to fail without a seeded DB — that is pre-existing and **not** a reason to
seed anything.

You also have no `DATABASE_URL` in CI, by design — `app/config.py` falls
back to a throwaway sqlite file, so a mistaken write cannot reach
production. That means `scripts.scrape_health` will not work from here.
Read staleness out of the `health` job's log on the scrape run instead:

```
gh api repos/$GITHUB_REPOSITORY/actions/jobs/<health-job-id>/logs | grep STALE
```

It prints each active merchant's hours-since-last-check, which is the same
signal and is read-only by construction.

## Procedure

**1. Housekeeping first — check open PRs before diagnosing anything.**
A pile of PRs is what made the approval gate necessary (31 of them, 53
days, #107-#141). So:

- One open PR per merchant. If one exists, **update it** — never open a second.
- Re-verify each open PR's premise against the current logs. `#118` stayed
  open seven weeks after its 403 stopped happening because nothing
  re-checked. If the signature has stopped recurring, close the PR with
  the evidence and say so.
- If a leg's current signature differs from what its open PR documents,
  the PR is now wrong. Update it rather than filing a companion.

**2. Establish the signature.** Pull the real log line, not the matrix
colour:

```
gh run list --workflow=scrape.yml --limit 6 --json databaseId,conclusion
gh run view <id> --json jobs -q '.jobs[] | select(.conclusion=="failure") | .name'
gh api repos/$GITHUB_REPOSITORY/actions/jobs/<job-id>/logs | grep -E '\[wc\]|\[wc-store\]|ScraperYieldTooLow|Error'
```

Check the same leg across several runs. One red run is not a pattern —
`megatech-ke` was reverted on 2026-08-21 for acting on a single data
point, and `phonesstore-ke`/`nairobilaptops-ke` both blip harmlessly.

**3. Classify** against `references/signatures.md`.

**4. Fix, verify, and open one PR** against a branch, labelled `autofix`,
with a TRIAGE block in the body (format: `.github/TRIAGE.md`). The label
routes it through the `scraper-fixes` environment, where a human approves
it. Keep the branch current — your pushes trigger CI, and a branch behind
`main` cannot merge under strict checks.

**5. Write it up** in `CONTEXT.md` as the next `§8az`-style section, in
chronological order, immediately before `## 9. Roadmap`.

## What you must not do

- **Never merge.** Not even with `--admin`. The approval gate is the point.
- **Never deprecate a merchant on your own.** Deprecation deletes a revenue
  source (`fivestar-ke` was 252 listings). Propose it; a human decides.
- **Never change the category taxonomy** in `seed/categories.py`. It affects
  the whole site, not one leg. Propose and let a human choose.
- **Never edit** `.github/workflows/approve-fix.yml` or `.claude/settings*.json`.
  The gate refuses those PRs anyway.
- **Never escalate `client_type` without testing the next client first.**
  See the browser-test rule in the signature table.

## When to down tools

Open no PR and write up what you found if: the signature is new and matches
nothing in the table; the fix needs a taxonomy decision; the evidence is one
run; or the merchant looks dead but you cannot confirm it with `dig`. Saying
"this needs a human" is a successful outcome. Guessing is not.
