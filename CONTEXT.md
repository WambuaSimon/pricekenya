# PriceKenya — Project Context

The canonical document for *why* this project exists, *what* it is, and *how* decisions were made. Update this when you learn something material — it's how future-you (and any agent) gets up to speed without re-doing research.

Last updated: 2026-07-07

---

## 1. The pitch in one paragraph

A price-comparison site for the Kenyan market, modelled on prisjakt.no (Norway) / PriceSpy. Users search a product, see prices from multiple Kenyan merchants side-by-side, view price history, and set drop alerts. Monetised first via affiliate (Jumia), later via display ads and merchant CPC. Mobile-first, since ~70% of Kenyan e-commerce traffic is mobile.

## 2. Market context (as of 2026-06)

- **Kenya is the 3rd largest e-commerce market in Africa.** Market reached KSh 299.45B in 2024. ~40M e-commerce users projected by end of 2026.
- **Mobile dominates**: 70%+ of e-commerce transactions on mobile. Smartphone penetration ~83.5%.
- **M-Pesa is the payment rail**: 70%+ of online transactions go through it. ~50M transactions/day across Kenya. Daraja API enables direct integration.
- **Competitive landscape**:
  - **Jumia Kenya** — biggest catalog, has affiliate API.
  - **Kilimall** — strong on cheaper Chinese brands; prices often 10–20% lower than Jumia for budget electronics.
  - **Sky.Garden** — fading.
  - **Copia** — shut down 2024.
  - Specialists: Phone Place Kenya, Avechi, Hotpoint, HiFi Corp, Safaricom Shop.
  - Informal: WhatsApp business catalogs, Instagram shops, Facebook Marketplace. Important but messy — deferred to v2.

## 3. How prisjakt.no works (reference model)

- **Data**: merchants submit structured product feeds (Avecdo-style). Prisjakt does *not* primarily scrape.
- **Revenue**: cost-per-click charged to merchants, plus display ads and ad-solution packages. Not affiliate-on-sale.
- **Features beyond price compare**: price history, drop alerts, expert/user reviews, wishlists, deep category taxonomy, an in-app AI advisor (thin layer over the product graph).
- **Operates as**: Prisjakt (Norway/Sweden), PriceSpy (UK/IE/NZ), Hintaopas (FI), Pagomeno (IT), leDénicheur (FR). Estimated revenue ~$10M.

## 4. How we differ for Kenya

We can't copy prisjakt's data model. Kenyan merchants don't publish clean feeds. Implications:

1. **Scrape, don't ingest.** Until merchants are convinced to push feeds, we pull HTML on a schedule. Jumia has an affiliate API — use it where possible.
2. **Product matching is the hard problem.** A Jumia listing "Tecno Spark 30C 5G 8GB+256GB" must merge with Kilimall's "Tecno Spark 30 C (8+256)" to be useful. Without good matching, we have two half-broken pages instead of one good one. This is where AI eventually earns its budget (embeddings + LLM disambiguation), not in the search box.
3. **Total cost > sticker price.** Delivery fee to county + M-Pesa charge + COD fee can flip "cheapest" between merchants. v1: add a county/payment selector that re-ranks offers by *landed* cost.
4. **Trust signals.** Counterfeit phones are a real Kenyan concern. Showing price-vs-history flags suspicious lowballs ("60% below 30-day average → likely counterfeit").

## 5. Is AI actually necessary?

**Short answer**: not for the search box, yes for matching.

| Use | Verdict |
|---|---|
| Conversational search ("Tecno phone under 20k with good battery") | Cherry on top, not the headline UX. Kenyan shoppers know what they want and want a fast price list. Build later. |
| Product matching across merchants | Worth every cent. Deterministic rules cover 70%; LLM disambiguates the rest. |
| Review summarisation | Useful, easy, free traffic on long-tail "is X any good in Kenya" queries. v1. |
| Counterfeit-spotting from listing language | High-value, easy to bolt on once we have history. v1. |
| Image-based search | Defer to v3+. |

## 6. Stack decisions

| Layer | Choice | Why |
|---|---|---|
| Backend | **FastAPI** | Async-friendly for scraping; clean DI; quick to ship. |
| Templates | **Jinja2 + HTMX + Alpine + Tailwind CDN** | Server-rendered HTML is the SEO gold standard (every product page must rank for `<model> price in Kenya`). HTMX gives interactivity without a build step. No JS bundle to babysit. |
| ORM | **SQLModel** | Pydantic + SQLAlchemy in one. Smooth with FastAPI. |
| DB | **SQLite (dev) → Render Postgres (prod)** | Schema kept portable, which is what made the 2026-10-04 move off Neon a `pg_dump`/`pg_restore` (OPERATIONS.md §8w). |
| Scraping | **httpx + selectolax** for static; **Playwright** as an opt-in extra | Selectolax is *fast* — important when scraping a few thousand pages/day on a free-tier VM. Playwright only when needed (JS-only renders, anti-bot checks). |
| Matching | Deterministic regex + slug canonical key; LLM hook left open | Cheap, debuggable, covers majority of titles. |
| Scheduling (dev) | APScheduler | Works in-process. |
| Scheduling (prod) | **GitHub Actions cron** | Free 2000 min/mo, no infra. |
| Hosting | **Render (web + DB) + GitHub Actions (cron)** | Co-locating the DB with the web service in Frankfurt keeps app→DB traffic on Render's private network and allows a real connection pool. ~$13.50/mo all-in; Oracle Cloud Always Free is the upgrade path if we outgrow Render. |
| Frontend framework | Considered **Next.js**, rejected for v0 | Two services / two languages slows solo iteration; SSR is not unique to Next; HTMX covers our interactivity. Reconsider if we want a polished mobile-app shell or want React contributors. |

## 7. v0 scope (what's in the repo today)

- Folder structure + dependencies pinned in `pyproject.toml`
- SQLModel schema: Merchant, Product, Listing, PriceHistory, Alert
- Deterministic title parser + match-or-create
- Jumia Kenya phones scraper (top 3 pages)
- Ingest pipeline: scrape → match → upsert listing → record price history
- FastAPI routes: home, search (HTMX live-results), product detail, click-out redirect, alert signup
- Server-rendered Jinja templates with Tailwind via CDN
- Seed loader (5 merchants, 12 sample listings, 30 days fake history) so the site runs end-to-end without scraping
- Alert dispatcher (stdout v0)
- APScheduler runner for local dev
- README with run + free-tier deploy instructions

## 8. Operations log — moved out of this repo (2026-08-24)

Sections 8 through 8j (live-scrape learnings, merchant expansion, and the
2026-07/08 outage triages) now live in `OPERATIONS.md`, which `.gitignore`
excludes.

**That exclusion did not actually take effect until 2026-10-26.** The ignore
rule was added here on 2026-08-24, but `.gitignore` has no effect on a file
git is already tracking, and `OPERATIONS.md` was. So it kept being committed,
and every section written since — 8k through 8ag — was published to a public
repo. The file is untracked for real now. Note that untracking is not
erasure: every version committed before that date is still readable in this
repo's git history.

Why: that log records, merchant by merchant, which bot-mitigation each one
runs and exactly what defeats it — read next to the merchant names and base
URLs in `scrapers/config/`, it is a step-by-step guide for any merchant who
wants to lock us out. It is also what got this repo picked up by
proxy-vendor lead-gen scraping GitHub for "residential proxy".

Two things this move does NOT do, both deliberate:

  - It does not remove the material from git history. Every section is
    still readable in the public commit log unless that history is
    rewritten.
  - It does not cover the per-merchant comments in
    `scrapers/config/wc_merchants.py`, which explain the same escalations
    and fixes inline and remain public.

## 8at. Scheduled triage — same seven legs, fivestar-ke confirmed broken, backlog now 24 PRs / 41 days (2026-12-09)

Continuing the chain §8as (#135, 2026-12-07) started. No `DATABASE_URL` and
no general web egress in this environment — confirmed again this pass (a
direct `httpx` probe of `fivestar.co.ke` from this sandbox hit `ProxyError:
403 Forbidden (agent proxy: no rule or network setting allows this host)`).
Signal is entirely `gh run list --workflow=scrape.yml`, `gh api
.../actions/jobs/<id>/logs`, and the `health` job's own DB-backed stdout.

Covered the last 4 scheduled runs (`47697873215` → `48187426003`,
2026-12-06 20:28 → 2026-12-08 23:31 UTC). Pulled the actual log line for
every red leg in the newest run rather than trusting matrix color.

**Seven of eight legs are unchanged from §8as — re-confirmed, not re-filed:**

| Leg | This pass's signature (run `48187426003`) | Already covered by |
|---|---|---|
| `all-quickmart` | `curl_cffi.requests.exceptions.HTTPError: HTTP Error 403` on the session-bootstrap GET | #115 |
| `all-xiaomi` | `ScraperYieldTooLow: xiaomi-ke: yielded ZERO listings but had 110 on record`, still zero diagnostic output before it | #129 |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on the default `PoliteClient`, every category | #123 (+ #114) |
| `wc-pixels-ke` | Real HTTP 200, body head now reads `<title>Website Suspended</title>` byte-for-byte — the clearest confirmation yet of the hosting-suspension diagnosis | #121 (deprecate) |
| `wc-armco-ke` | Real HTTP 200, same non-WooCommerce JS-build-tooling shell since §8u, no fixable `client_type` signature | #112 (diagnostic widen only; root cause still open) |
| `wc-nextbuy-ke` | `RetryError[HTTPStatusError]` on the default `polite` client, `phones` leg | #122 (+ #107/#113) |
| `naivas-ke` | Matrix leg stays green; only the `health` job's DB-backed table shows it stale | #127 (diagnostics-only; root cause still open) |

Spot-checked #115, #121, #122, #123, #129, #108, #111, #112 with
`gh api .../pulls/<n>` — all report `mergeable_state: clean` /
`mergeable: true` against current `main`.

**`wc-jojabo-ke` is resolved.** It does not appear in run `48187426003`'s
job list at all — #104 (merged 2026-10-29) holds. The `health` table shows
it at 0.2h, fully fresh. #108 and #111 (both still open, both about
jojabo-ke's diagnostic/retry handling) are now stale duplicates of an
already-merged fix and should be closed rather than merged — flagging,
not acting, since this pass didn't open either of them.

**`wc-fivestar-ke` graduates from "noise" (§8as) to confirmed broken.**
Failing in all 4 runs checked this pass, and the `health` job's own
BROKEN list now carries it in place of jojabo-ke (which dropped off
because it's fixed):

```
BROKEN: 8 active merchant(s) stale > 30h
  armco-ke       1685.0h STALE (29 listings)
  nextbuy-ke     1553.9h STALE (78 listings)
  mybigorder-ke   881.7h STALE (237 listings)
  quickmart-ke    796.0h STALE (553 listings)
  pixels-ke       593.5h STALE (50 listings)
  naivas-ke       545.5h STALE (214 listings)
  xiaomi-ke       448.7h STALE (110 listings)
  fivestar-ke      64.0h STALE (252 listings)
```

Diagnosis is still inconclusive, not guessed at: every leaf logs `page1
zero cards (status 200, body head): '<!DOCTYPE html> ... Cache-control:
no-cache ... Pragma: no-cache ... Expires: 0 ...'`, but the 300-char
snippet cuts off inside `<head>`, before any `<script>` tag could appear —
so there's no way to tell from this log alone whether it's the
`setTimeout(...window.location.reload...)` JS-refresh shell (→
`playwright-stealth`, the fix that held for housewife-ke/megatech-ke/
quest-ke) or something else. This is the exact blind spot #109 (open,
unmerged, `body_head` 300 → 2000 chars) already exists to fix — not
re-filed as a merchant-specific PR, since #109 covers it generically for
every WooCommerce merchant, fivestar-ke included. If #109 merges before
the next scheduled run, that run's log should be enough to diagnose
fivestar-ke without guessing.

**The backlog, pulled fresh this pass:** 24 open PRs (`#107-#135`, minus
a few numbers already closed as duplicates), still `mergeable_state: clean`
against current `main` for every one spot-checked. Nothing has merged
since #105 on 2026-10-29 — **41 days, ~82 scheduled scrape runs.** Every
BROKEN merchant's stale-hours figure is larger than §8as recorded two days
ago; the gap is still widening, not holding steady.

**Not a diagnosis gap, a merge gap — now in its tenth consecutive pass.**
This is the tenth scheduled pass since §8ah (2026-11-11, #116) to
independently re-derive the same root causes and find them already filed,
correct, and unmerged. The fixes remain small (a one-line `client_type`
change, or a diagnostic-only print) and individually `mergeable: true`,
but merging them is outside this task's scope — it needs an operator to
work through #107-#135 directly, including closing #108/#111 as
superseded by the already-merged #104. Repeating the standing note from
§8ar/§8as: #109/#111/#112/#113/#114 all touch the same functions in
`scrapers/common/woocommerce.py` and were opened separately against
`main`, so merging one will likely require re-resolving the others.

No new fix PR opened this pass — every finding was already filed, and
`wc-fivestar-ke`'s new confirmed-broken status is still blocked on the
same diagnostic-widening fix (#109) already in the backlog. No scraper
code changed, so `python3.13 -m pytest -q` (all pass) and `python3.13 -m
ruff check scrapers/ tests/` (clean) were verified against unmodified
`main`.

## 9. Roadmap

### v0.5 — make it production-credible
- Real scrapers for Kilimall, Phone Place, Avechi, Safaricom Shop
- Click logging (`out/{listing_id}` → write a Click row before redirect) for revenue attribution
- robots.txt + sitemap.xml generated from DB
- JSON-LD `AggregateOffer` (already on product page) extended to category pages
- Wire SMTP for real alert emails

### v1 — differentiators
- LLM disambiguation queue for titles the regex can't parse (see §12 for the plan)
- Total-cost calculator (county + payment method)
- Counterfeit/lowball flag from price history
- Category expansion: tablets → laptops → TVs → home appliances → groceries

### v2 — scale + monetise
- Merchant self-serve dashboard (CPC bidding, featured placements)
- AdSense
- WhatsApp/Instagram informal-seller ingestion
- PWA polish
- Optional AI conversational search

## 10. Risks to actively manage

| Risk | Mitigation |
|---|---|
| Scrapers get blocked | Polite client (UA, delay, retry). Plan to add residential proxies if needed. Keep Playwright as fallback. |
| Stale prices erode trust | Show "last checked X ago" on every offer. Alert if a merchant hasn't updated in >24h. |
| Legal — ToS scraping | Public price scraping is generally defensible. Don't republish product copy verbatim; always link out; honour robots where reasonable. |
| Product matching errors | Track matched-without-confidence rate. Manual review queue from v0.5. |
| Free-tier limits | GitHub Actions cap → batch scrapes. Render cold starts → acceptable for v0; cache aggressively. |
| Affiliate program changes | Don't depend on a single program — Kilimall + AdSense as second/third revenue legs. |

## 11. Where the canonical research lives

- This file is the canonical doc.
- Memory: `~/.claude/projects/-Users-simonmuia/memory/project_kenya_price_comparison.md` and `reference_pricekenya_context_doc.md` point here.
- External sources (used 2026-06-30): wecantrack.com on comparison-site revenue, Avecdo on Prisjakt feeds, mybigorder.com on Kenyan online stores, kwetucollections.co.ke on Jumia vs Kilimall, trade.gov Kenya eCommerce guide, Statista eCommerce Kenya.

## 12. Tier 1 AI matching — plan (2026-07-07)

Framing: of every AI feature we could bolt on, cross-merchant matching is the only one that's actually a moat. Chatbot / conversational search / recommendations either won't move the needle at Kenyan buyer intent or will be eaten by Google's AI Overviews. Matching compounds — every extra merchant match makes every product page more valuable, which strengthens SEO, which brings more traffic, which makes the next matching improvement more valuable.

### 12.1 What we have today

- 14 category parsers in `matching/*.py` (~2,700 LOC). Each extracts brand/model/specs from a merchant title via hand-tuned regex, produces `canonical_key = "brand|model|storage|ram"`, and inserts into `Product`.
- Deterministic string-equality merge via `canonical_key`.
- Silent drop at `matching/match.py:39` when the regex fails (`# v1 hook: drop into LLM disambiguation queue. For v0, just skip.`).

### 12.2 Concrete gaps

| Gap | Cost today |
|---|---|
| Regex-fail listings are dropped silently | Lost merchant coverage every scrape. Directly hurts value prop and SEO signal. |
| `canonical_key` string-equality is brittle | Any brand-alias miss (e.g. "Apple iPhone 16" vs "iPhone 16") splits one product into two → fragments price data, weakens ranking, splits history. |
| New category = 200-350 LOC hand-tuned parser | Coverage grows slowly. Every category rollout is a project, not a config change. |
| No confidence signal from the parser | "Matched" is binary. No way to flag "parsed but suspicious" (e.g. two `128GB` mentions) for review. |

### 12.3 Phase 0 — LLM fallback for extraction failures

Replace the silent drop at `match.py:39` with a Claude Haiku 4.5 call.

- New module `matching/llm_extract.py`, one function `extract(title, category) -> ParsedTitle | None`.
- Structured output — JSON schema per category, mirrors `ParsedTitle.specs`. Forces Haiku to return only fields that exist.
- Result flows back through the existing `canonical_key` construction; nothing downstream changes.
- New table `LlmExtractionLog(title, category, response, latency, cost_usd, created_at)`. Every call logged. Turns the fallback into a free evaluation dataset.
- Guardrails: 3s timeout; per-category rate limit (broken scraper can't blow up the bill); title-hash cache (same title from three merchants = one LLM call); prompt-cache the system prompt (~90% cost cut on repeat calls).
- On failure (timeout, 5xx, unparseable JSON) → drop as today. Never worse than the status quo.

**Cost math** (rough): assume ~100k listings/month ingested, ~10% currently regex-fail. That's ~10k LLM calls/month at ~400 input + 100 output tokens each. Haiku 4.5 at ~$1/M input, ~$5/M output → **~$0.90/month**. With prompt caching, **~$0.30/month**. Even 10× volume stays under $10/month.

**Success metric:** count of listings that used to be dropped but now attach to a Product. Reported weekly. If <1% of ingested volume, we rip it out cheaply.

### 12.4 Phase 1 — embedding-based reconciliation

Only after Phase 0 has a month of data.

- Add `Product.embedding` (blob, 384-dim float32) using `sentence-transformers/all-MiniLM-L6-v2`. Free, CPU, ~10ms per title.
- Before creating a new Product: compute embedding, find nearest neighbor in same `category_slug`. If cosine > 0.90 and `canonical_key` differs → merge candidate. Auto-merge at >0.95, review queue for 0.90–0.95.
- Catches the "same product, different canonical_key" bug class (brand aliases, alt spellings, spacing differences).
- Storage: SQLite blob column is enough at current scale. Switch to pgvector when we migrate to Postgres.
- Side benefit: Related Products (shipped 2026-07-07, currently sorted by absolute price distance) can switch to embedding cosine for smarter "similar" — better UX, better internal linking.

Cost: zero API. One-time bulk-embed of existing products (~2k rows × 10ms = 20s). Adds ~10ms to ingest latency per listing.

### 12.5 Phase 2 — replace category parsers entirely (contingent)

Only if Phase 0 shows LLM extraction quality matches or beats regex parsers head-to-head on a labelled sample. If it does, swap `_PARSERS` entries in `matching/match.py:30` to point at the LLM extractor. Adding a new category becomes a one-line schema entry.

Do not do this speculatively. Regex parsers are fast, deterministic, and free — the LLM has to earn the replacement.

### 12.6 Explicitly not proposing

- No vector DB (Pinecone / Weaviate). sqlite-vec or a blob column is enough.
- No fine-tuning. Off-the-shelf embeddings + a small LLM cover this cleanly.
- No chatbot / natural-language search / recommender. Different rabbit holes, different ROI curve.
- No ripping the ingest architecture. Everything slots into the existing `matching/match.py` shape.

### 12.7 Risks

| Risk | Mitigation |
|---|---|
| LLM hallucinates a spec that doesn't exist | Structured output + per-category JSON schema + every call logged for review. |
| Anthropic API outage | Ingest drops the listing exactly like today. No worse than v0. |
| Cost surprise from a broken scraper | Per-category rate limit + hard daily cap in the Anthropic dashboard. |
| Wrong auto-merge in Phase 1 | Conservative auto threshold (0.95+). 0.90–0.95 goes to a review inbox until we trust it. |

### 12.8 Open decisions

1. **Model:** Claude Haiku 4.5 (default — same ecosystem as Claude Code, first-class structured output) or Gemini Flash / GPT-4o-mini?
2. **Phase 0 scope:** just the LLM fallback, or bundle Phase 1 embeddings in the first PR? Default: ship Phase 0 alone. A month of data tells us whether Phase 1 is even needed.

## 13. Tier 1 AI matching — implementation (shipped 2026-07-07)

Both phases landed dark (feature flags default false) covering all 16 category
slugs — the 14 with regex parsers plus the two orphaned scraper-only slugs
`freezers` and `water-dispensers` (100% drop → LLM-only recovery).

**Decisions taken vs §12:**
- Model: **Gemini 2.0 Flash** (free tier, 1500 req/day, native `response_schema` JSON output). Chosen over Haiku 4.5 to avoid needing a paid API account for v1.
- **Both phases shipped together.** The embedding merge in Phase 1 also protects against LLM-composer drift from the regex parsers.
- Embeddings: **MiniLM (`sentence-transformers/all-MiniLM-L6-v2`)** as an OPTIONAL dep (`pyproject.toml [embeddings]`). Web tier never imports `sentence_transformers` — enforced via `matching.embeddings.ALLOW_ENCODE` flag flipped only by scraper/CLI entrypoints. A dedicated web-isolation test guards this invariant.

**New surface area:**
- `matching/compose_keys.py` — one `compose_<slug>` per category. Same key format as the regex parser for that slug. LLM-parsed and regex-parsed products merge on identical canonical_keys.
- `matching/llm_extract.py` — Pydantic response schema per slug, ThreadPoolExecutor-wrapped Gemini call with a 3s timeout, DB-cache dedup via `title_hash`, per-category daily cap read from `LlmExtractionLog`.
- `matching/embeddings.py` — lazy MiniLM loader; `encode`, `cosine`, `find_nearest`; naive O(N) scan over same-category products (move to pgvector when a category >50k or p95 >100ms).
- `db/models.py` gained `LlmExtractionLog`, `ProductMergeCandidate`, `Product.embedding` (blob).
- `scripts/backfill_embeddings.py` — one-shot batch embed for existing products.
- `app/routes/admin.py` + `templates/admin/merge_review.html` — X-Admin-Key gated `/admin/merge-review` for 0.90–0.95 cosine candidates.
- Test suite: `tests/test_compose_parity.py` (guards drift), `tests/test_llm_extract.py`, `tests/test_match_llm_fallback.py`, `tests/test_embeddings.py`, `tests/test_admin_merge_review.py`. 213 pass, 1 skipped (embeddings, needs the extra installed).

**How to flip on:**
1. `LLM_FALLBACK_ENABLED=true` + `GEMINI_API_KEY=...` for Phase 0.
2. `pip install -e '.[embeddings]'` on the scraper worker, then `EMBEDDING_ENABLED=true`.
3. `python -m scripts.backfill_embeddings --category phones` to seed vectors.
4. `ADMIN_KEY=<secret>` to open the review page; browse to `/admin/merge-review` with `X-Admin-Key` header.

**Cost math to watch (Phase 0):** free-tier Gemini 2.0 Flash is 1500 req/day. `llm_daily_cap_per_category` default 500 across 16 slugs = 8000 potential/day, well under any single-project quota. If we approach the cap in prod, the natural next step is prompt caching or moving to a paid tier.

## 13. Security advisories assessed

A dated record of upstream advisories we checked this project against, so a
later reader can tell "were we affected by X?" without redoing the work.

### 2026-10 — eMudhra intermediate CA compromise; Node.js and PHP releases

Prompted by Render's 2026-10-23 customer notice covering three advisories.

| Advisory | Verdict |
|---|---|
| PHP2Shell | Not affected — no PHP, no Docker image in this repo. |
| Node.js TLS hostname bypass + Brotli RCE | Not affected — no Node runtime; the web service is the native Python runtime. GitHub's own Actions runner executes Node-based actions, which is GitHub-managed, not ours. |
| eMudhra / emSign intermediate CA key compromise | **Was affected, via `certifi`. Fixed.** |

**Why eMudhra reached us.** Eight eMudhra intermediates had recoverable
private keys. They chain to four roots; exactly one of those — `emSign ECC
Root CA - G3`, a cross-signer — was present in the `certifi` bundle this
project installs. Because Python's HTTP clients trust `certifi` rather than
the OS store, every outbound HTTPS call inherited that trust. The widely
reported Sectigo cross-sign path did **not** apply: it chains to `AAA
Certificate Services`, which Mozilla had already dropped, so it was never in
our bundle. `emSign Root CA - G1` is still in `certifi` and that is correct —
it did not issue the compromised intermediates and must not be stripped.

**Fix.** `certifi>=2026.10.19` is the first bundle to drop the affected root;
the floor is now explicit in `pyproject.toml`. There is no lockfile, so every
build re-resolves — which is exactly why the floor is written down rather than
left to `curl_cffi`'s transitive requirement.

**Both HTTP clients are covered, for different reasons.** `httpx` reads
`certifi` directly. `curl_cffi` prefers `ssl.get_default_verify_paths()` and
only falls back to `certifi`, so on a host whose Python ships its own OpenSSL
CA file it will silently use that instead — a store `pip` cannot update. On the
Linux runtime that path is the distro store, refreshed when the service
rebuilds.

**Provenance note.** The `pyproject.toml` floor was committed by accident
inside #93 ("Cache product images in R2"), an unrelated PR, rather than under
its own change. The pin itself is correct and was verified in a production
build; only its attribution is wrong. This section is the audit trail that
commit should have carried.
