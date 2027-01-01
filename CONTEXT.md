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

### 8ah. Stale-merchant triage (2026-11-11) — the backlog, not the merchants, is the finding

No DB access this pass (no `DATABASE_URL`), so signal came entirely from the
`scrape.yml` matrix on GitHub Actions, per the `MIN_PRIOR_LISTINGS_FOR_CHECK`
floor change recorded in the pre-2026-10-26 operations log (git history only
now — see §8 above for why that log stopped being committed). Covered the
last 4 completed scheduled runs, 2026-11-09 06:23 → 2026-11-10 19:42 UTC.

**Numbered 8ah, not 8k.** The task that kicked off this pass assumed
`CONTEXT.md`'s own lettering stopped at §8j, which is true for this file —
but the *log* didn't stop there, it just stopped being committed here.
`OPERATIONS.md`'s git history (last tracked at commit `91fa5f1~1`) already
used §8k through §8ag before the 2026-10-26 untracking. Picking "8k" again
in this file would collide with that history for anyone who goes looking.
Continuing from §8ag instead.

**Five legs failed in all 4 runs: `all-quickmart`, `all-mybigorder`,
`wc-jojabo-ke`, `wc-armco-ke`, `wc-nextbuy-ke`.** Every one of them already
has an open, clean, mergeable PR against it — #106/#108/#111 (jojabo-ke),
#112 (armco-ke), #107/#113 (nextbuy-ke), #110/#114 (mybigorder-ke), #115
(quickmart-ke). Pulled the freshest job log for each this pass and
confirmed, leg by leg, that the failure signature is byte-for-byte what
those PRs already document — no new breakage, nothing re-diagnosed, no new
PR opened. (Three legs — `techstore-ke`, `newmatic-ke`, `solarstore-ke` —
failed once each in this 4-run window with green runs on both sides; per
the standing megatech-ke lesson, a single red run with no second data point
is noise, not a pattern, and gets no action.)

**The actual problem is that nothing has merged since PR #105 (2026-10-29).**
Ten PRs are open, all `mergeable_state: clean`, oldest from 2026-10-31. That
is the same unmerged-backlog failure mode §8r first flagged in 2026-09-21 —
each pass keeps correctly declining to guess a fix, correctly adding a
diagnostic instead, and then nobody ships the diagnostic, so the next pass
reads the same inconclusive log a week later. Two pairs in the current
backlog are near-duplicates of each other (jojabo-ke: #106 and #108 propose
the identical escalation off two separate triage passes; mybigorder-ke: #110
and #114 add the same class of diagnostic at different snippet sizes) —
a symptom of the same root problem, not a new one.

**Recommended merge order, not a re-diagnosis:** the diagnostic-only PRs
first (#109, #111, #112, one of #107/#113, one of #110/#114) so the next
scheduled run actually produces the evidence the open question needs,
*then* the two live escalations that already have solid repeated-pattern
evidence behind them (#115 quickmart-ke, confirmed on 6 runs; and whichever
of #106/#108 survives for jojabo-ke) — in that order, so an escalation isn't
landing on top of a diagnostic rewrite it would otherwise conflict with.
`wc-armco-ke` and `wc-nextbuy-ke` still don't have a fixable signature yet
(no TLS-fingerprint or JS-challenge match for armco-ke's non-WooCommerce
shell; nextbuy-ke's price markup still isn't visible in the captured
snippet) — both correctly stay diagnostic-only until the widened snippets
actually ship and come back with something to act on.

## 8ai. Scheduled triage (2026-11-13) — the backlog, not diagnosis, is the problem

No `DATABASE_URL` in this environment; signal came entirely from the
`scrape.yml` matrix on GitHub Actions, covering the 4 most recent
scheduled runs (2026-11-11 06:14 → 2026-11-12 20:38 UTC).

Six legs failed in all 4 runs: `all-quickmart`, `all-mybigorder`,
`wc-jojabo-ke`, `techstore-ke`, `wc-armco-ke`, `wc-nextbuy-ke`.

**Four of six were already covered by open PRs from prior triage
passes.** Re-verified each against this pass's fresher CI evidence and
found nothing changed: `wc-jojabo-ke` (cffi → playwright-stealth
escalation, #106/#108 — closed #106 as a duplicate, kept #108),
`all-quickmart` (same escalation, #115), `all-mybigorder` (zero-card
diagnostic, #110/#114 — closed #110 as a duplicate, kept #114).
`wc-armco-ke` and `wc-nextbuy-ke` remain genuinely inconclusive — neither
matches a known fixable signature, and diagnostics for both have already
been widened by #107/#109/#112/#113. Not re-diagnosed.

**Two were genuinely new.** `techstore-ke` failed for the first time ever
(unmodified since 2026-09-09) starting between 2026-11-08 17:55 and
2026-11-09 06:23 — the same cffi-escalation signature jojabo-ke and
quickmart-ke each hit the same week. Fixed in #118.

**Process miss worth naming plainly.** This pass initially re-diagnosed
and opened a PR for `jojabo-ke` *before* checking the existing PR
backlog, duplicating #106/#108 a third time (#117, closed once the
backlog check caught it). Check `list_pull_requests(state=open)` before
diagnosing anything, not after — the §8r process note already said this;
this pass is a fresh example of what skipping it costs.

**The real finding is throughput, not diagnosis.** Nothing has merged
since #105 (2026-10-29) — over two weeks and 70+ scheduled runs ago. #116
(2026-11-11) already flagged this exact backlog and recommended a merge
order; it is itself still unmerged. Every open PR reports `pytest`/`ruff`
clean and `mergeable_state: clean` against `main`. Recommended order,
unchanged from #116: diagnostics-only first (#107, and one of
#109/#112/#113 — these three overlap and may conflict with each other),
then the live escalations (#108, #115, #118).

No merchant-specific signatures or body-head markup recorded here — see
the individual PR descriptions linked above for the CI evidence, per
this section's own rationale for keeping that detail out of a committed,
aggregated log.

Verification: `python3.13 -m pytest -q` (all pass) and `python3.13 -m
ruff check scrapers/ tests/` (clean), run before this pass's changes.

## 8aj. Scheduled triage — no new breakage, backlog now eleven PRs deep (2026-11-15)

No DB access this pass (no `DATABASE_URL`), so signal came from the
`scrape.yml` matrix on GitHub Actions. Covered the last 4 completed
scheduled runs (`43380542098` → `43624036661`, 2026-11-13 06:42 →
2026-11-14 17:59 UTC) via per-job status, cross-checked against a further
4 runs back to 2026-11-11 06:14 to separate persistent breaks from noise.

**Housekeeping first, per the standing process note.** `gh api
repos/WambuaSimon/pricekenya/pulls?state=open` returned **eleven** open
PRs (#107-#109, #111-#116, #118-#119), none merged since #105 (merged
2026-10-29) — 17 days and roughly 34 scheduled runs with nothing landing.

Five legs failed in every run checked this window: `all-quickmart`,
`all-mybigorder`, `wc-jojabo-ke`, `wc-armco-ke`, `wc-nextbuy-ke`. **Every
one already has an open, clean, mergeable PR against it**
(#115 quickmart-ke, #110/#114 mybigorder-ke, #108/#111 jojabo-ke, #112
armco-ke, #107/#113 nextbuy-ke). Pulled the freshest job log for each and
confirmed the failure signature matches what those PRs already document,
byte for byte — nextbuy-ke's widened diagnostic (merged earlier as part of
PR #80) now reports `anchor=True price=False title=True` on every attempt,
confirming the card's price node is the one piece of markup that no longer
matches any of `_extract_product`'s known `.price` selectors on nextbuy's
custom theme — but the captured snippet still cuts off before the price
markup itself, which is exactly what open PR #113 (800 → 4000 chars) would
fix. No new PR opened for any of the five — would just be a twelfth
corroboration of diagnoses already settled.

**New this pass: a fix PR's own premise may have expired.** `techstore-ke`
failed 4/4 runs through 2026-11-12 (the evidence behind PR #118, opened
2026-11-13, proposing `client_type: "playwright-stealth"`), then came back
green on every one of the 3 scheduled runs since — **without PR #118
merging**. Confirmed `main` is still at #105 and `scrapers/merchants/
techstore.py` is unchanged; pulled the first green run's job log
(`43380542098`) directly and it's a clean exit, no diagnostics, not a
masked failure. This is the inverse of the megatech-ke lesson (§8j): there
the risk was reverting a fix that had already stuck; here the risk is
merging a fix for a break that may have resolved on its own before the fix
ever shipped. Not closing or editing #118 — flagging it here for whoever
reviews it to re-run the matrix check before merging, since 3 clean runs
on the unpatched client is itself evidence worth weighing.

Two single-run blips, not acted on per the megatech-ke lesson: `pixels-ke`
(new — every leaf returned a real HTTP 200 whose body is a host-level
"Website Suspended" placeholder page, not a theme or a challenge shell; one
run of evidence only, but if this recurs next pass it reads as the same
class of call made for hisense-kenya-ke in #105 — a real response with
nothing to scrape, not a `client_type` problem); `phonesstore-ke` (new —
`RetryError[HTTPError]` on `cffi`, the same escalation-class signature
several other merchants already outgrew on cffi, but one run against 919
listings on record isn't enough to act on yet).

**The backlog, not the merchants, is still the finding.** Eleven PRs open,
oldest from 2026-10-31 (15 days), spanning diagnostics-only changes,
two live fixes, and three write-ups including this one's two predecessors
(#116 §8ah, #119 §8ai). Recommended order for whoever merges next: land
the diagnostic-only PRs first (#109, #111, #112, and one of #107/#113),
then re-verify current CI before merging the live fixes (#108 jojabo-ke,
#115 quickmart-ke, and #118 techstore-ke specifically, given the finding
above), then land #116/#119/this write-up for the record.

## 8ak. Scheduled triage — pixels-ke's single-run blip recurs, backlog now twelve PRs deep (2026-11-17)

No DB access this pass (no `DATABASE_URL`), so signal came from the
`scrape.yml` matrix on GitHub Actions. Covered the last 4 completed
scheduled runs (`43685526442` → `43965574920`, 2026-11-15 06:27 →
2026-11-16 21:59 UTC).

**Housekeeping first, per the standing process note.** Twelve PRs open
(#107-#109, #111-#116, #118-#120), none merged since #105 (2026-10-29) —
19 days and roughly 38 scheduled runs with nothing landing. #106, #110 and
#117 (earlier jojabo-ke/mybigorder-ke attempts) are closed unmerged,
superseded by later PRs in the same backlog.

Six legs failed in every run checked this window: `all-quickmart`,
`all-mybigorder`, `wc-jojabo-ke`, `wc-pixels-ke`, `wc-armco-ke`,
`wc-nextbuy-ke`. The `health` job also failed in all 4 runs — not an
independent bug, it's the DB-driven stale guard (§8ag's `tclke-ke` fix)
correctly reporting that these same six legs are stale past 30h; `python
-m scripts.scrape_health` output on run `43965574920` lists exactly these
six as `active ... STALE` (armco-ke 1155.6h, nextbuy-ke 1024.5h, jojabo-ke
497.2h, mybigorder-ke 352.2h, quickmart-ke 266.5h, pixels-ke 64.0h).

Five of the six already have an open, clean PR against them
(#115 quickmart-ke, #114/#110 mybigorder-ke, #108/#111 jojabo-ke, #112
armco-ke, #107/#113 nextbuy-ke), and the freshest job log for each matches
what those PRs already document. No new PR opened for any of the five —
same call §8aj made, would just be a thirteenth corroboration of
diagnoses already settled.

**pixels-ke crosses from blip to break.** §8aj (2026-11-15) flagged this
as a single-run blip — one `wc` leaf returning a real HTTP 200 whose body
is a host-level "Website Suspended" placeholder, not a theme or challenge
shell — and explicitly deferred acting on it: "if this recurs next pass it
reads as the same class of call made for hisense-kenya-ke... a real
response with nothing to scrape, not a `client_type` problem." Checked all
4 runs this pass (`43685526442`, `43748928513`, `43816605238`,
`43965574920`, spanning 2026-11-15 06:27 → 2026-11-16 21:59 UTC): identical
signature on every category, every run —
`[wc] pixels-ke/<leaf> page1 zero cards (status 200, body head: '<!DOCTYPE
html>... <title>Website Suspended</title> ...')`. Unchanged for 2+ days
across 4 consecutive scheduled runs. **Deprecated** (PR opens alongside
this write-up) — removed from `scrapers/config/wc_merchants.py` and the
`scrape.yml` matrix, dated comment left at both sites. 50 listings;
phone/laptop/tablet/camera catalog already covered by Jumia / Kilimall /
Phone Place / Avechi.

**techstore-ke's recovery (flagged in §8aj) still holds.** Not in this
pass's failure list on any of the 4 runs; `scrape_health` output on
`43965574920` shows it fresh at 0.2h, not stale. PR #118 (escalate
`client_type` to `playwright-stealth`) is still open and still unmerged —
flagging again, as §8aj did, for whoever reviews it to re-run the matrix
check before merging, since this is now 2+ pay periods of clean runs on
the unpatched client.

**The backlog, not the merchants, is still the finding.** Twelve PRs open
before this pass (thirteen counting this one), oldest (#107) from
2026-10-31 (17 days), and nothing has merged in 19 days. Recommended order
for whoever merges next is unchanged from §8aj: diagnostic-only PRs first
(#109, #111, #112, one of #107/#113), re-verify current CI, then the live
fixes (#108 jojabo-ke, #115 quickmart-ke, #118 techstore-ke — re-check
techstore-ke's premise first per above), then the write-up PRs.

## 8al. Scheduled triage — two stale diagnoses flipped to a shared TLS-fingerprint signature, backlog now fourteen PRs deep (2026-11-19)

No `DATABASE_URL` in this environment; signal came entirely from the
`scrape.yml` matrix on GitHub Actions (`MIN_PRIOR_LISTINGS_FOR_CHECK` at 5,
so a zero-yield leg fails red instead of exiting 0 silently). `gh` CLI was
available and used directly, falling back to `gh api .../logs` for job log
content (worked this pass, unlike several prior passes where the Azure blob
redirect 403'd).

**Housekeeping first, per the standing process note.** `gh api
repos/WambuaSimon/pricekenya/pulls?state=open` returned **thirteen** open
PRs (#107–#121), none merged since #104/#105 (2026-10-29). Checked each
against this pass's own evidence before doing anything:

| PR | Merchant | Still matches current evidence? |
|---|---|---|
| #108 | jojabo-ke → playwright-stealth | Yes — confirmed byte-for-byte on the newest run (`RetryError[HTTPError]` on cffi, job `135110516498`). |
| #115 | quickmart-ke → playwright-stealth | Yes — confirmed (`HTTPError 403` on the session-bootstrap GET, job `135110512628`). |
| #121 | Deprecate pixels-ke ("Website Suspended") | Yes — confirmed, 4/4, identical body head. |
| #112 | Widen armco-ke's zero-cards snippet | Yes — armco-ke's non-WooCommerce shell signature is unchanged (job `135110519811`); still no fixable `client_type` signature and still no deprecation-criteria match, now 8+ weeks running. |
| #113 | Widen nextbuy-ke's selector-drift snippet | **Stale** — see below. |
| #114 | Add mybigorder-ke zero-card diagnostic | **Stale** — see below. |
| #118 | Escalate techstore-ke → playwright-stealth | **Stale, recovered.** techstore-ke is green on all 4 of this pass's runs (and has been since shortly after the PR's own evidence window closed, 2026-11-13). Flagging rather than closing — per the task's own brief, only act on persistent breakage, and a recovered leg is exactly the "don't merge on stale evidence" case the megatech-ke lesson named. Recommend whoever reviews the backlog re-run the matrix check before merging #118. |
| #107, #109, #111 | woocommerce.py diagnostic widenings (jojabo-ke RetryError-unwrap, general snippet widening) | No conflict — these are general diagnostic improvements, not merchant-specific claims that could go stale. |
| #116, #119, #120 | CONTEXT.md §8ah/§8ai/§8aj write-ups | Each inserts at the same anchor point (end of §8), so whichever merges first will force a one-line rebase on the others — same collision class §8q/§8r already hit. Not re-written here; this section picks the next free letter (§8al, after #121's §8ak) to avoid colliding with any of them. |

**The actual new finding: nextbuy-ke and mybigorder-ke's long-standing diagnoses both went stale on the same day.** Covered the last 6 scheduled runs (`43816605238` → `44391525444`, 2026-11-16 06:25 → 2026-11-18 20:29 UTC) for these two merchants specifically, since their matrix color alone (red, unchanged for weeks) would have hidden a signature change exactly the way armco-ke's color has stayed red for two months on one unchanging signature.

| Merchant | Old signature (held through 2026-11-17 ~08:00) | New signature (2026-11-18 07:25 onward, 2/2 clean runs) | Verdict |
|---|---|---|---|
| **wc-nextbuy-ke** | `N card(s) matched but zero extracted (selector drift?)` on the Astra theme — PR #113's target, unchanged since 2026-10-09 | `[wc] nextbuy-ke/phones page1 GET failed: RetryError: RetryError[<Future ... raised HTTPStatusError>]` on the default `polite` client, no diagnostic markup at all. One transitional run (`44173996810`, 2026-11-17 20:53) showed a mix: 1 of 3 category URLs timed out while the other 2 still showed selector drift. | **Fixed** (PR #122). `client_type: "cffi"` — the textbook TLS-fingerprint escalation. PR #113's diagnostic widening is stale for now but harmless; not closed, just superseded. |
| **all-mybigorder** | Genuinely silent zero-yield, no exception at all — PR #114's target | `mybigorder: <slug> page 1 failed (RetryError: RetryError[<Future ... raised HTTPStatusError>]); skipping rest of this category` on every one of 10 categories — the diagnostic print PR #114 proposes already exists on `main` (added in an earlier pass) and fired cleanly once there was something to catch. | **Fixed** (PR #123). Swapped `PoliteClient` → `CffiPoliteClient` in `mybigorder.py` — same fix, same signature class. PR #114 is stale for now but harmless; not closed, just superseded. |

Both merchants flipped signature in the same ~11-hour window (2026-11-17 20:53 → 2026-11-18 07:25), on unrelated domains and unrelated scraper code paths. Flagging the coincidence rather than asserting a shared cause — nothing here distinguishes "two merchants' hosts independently tightened Cloudflare/WAF posture the same week" from "something about the GHA IP pool changed reputation that week," and this pass has no way to tell which from CI logs alone.

**wc-smartphoneskenya-ke** failed once (`44042097764` only), green on the 3 runs since — noise, per the standing megatech-ke lesson. No action.

**The backlog is now fourteen PRs deep** (#107–#123) spanning 2026-10-31 → 2026-11-19, with nothing merged since #105 three weeks ago. This pass adds two genuine fixes (#122, #123) on top of that pile rather than shrinking it, because the underlying evidence changed and shipping a correct fix beats leaving a known-stale one as the only open item for these two merchants. The recommendation from every prior pass since §8ab stands: an operator needs to merge the surviving, still-accurate PRs (starting with the ones in the table above marked "Yes") before the next triage pass has to re-verify all of them yet again.

`python3.13 -m pytest -q` — all tests pass. `python3.13 -m ruff check scrapers/ tests/` — clean. Both verified with the nextbuy-ke/mybigorder-ke changes applied, before either fix PR was opened.

**Cross-check against the deprecation list.** No already-deprecated merchant (7 Shopify, techonline-ke, zuka-ke, finetech-ke, overtech-ke, nairobitvshop-ke, tclke-ke, smartdevices-ke, eamobitech-ke, audiocom-ke, hisense-kenya-ke, sollatek-ke's stray row) produced any signal in this window.

## 8am. Scheduled triage — all-xiaomi's silent zero-yield, and the PR backlog crosses three weeks (2026-11-23)

No `DATABASE_URL` in this environment, so signal came entirely from the
`scrape.yml` matrix on GitHub Actions. Covered the last 6 completed
scheduled runs (`44609940827` → `45061761320`, 2026-11-19 20:33 →
2026-11-22 19:36 UTC) via per-job status, not run conclusion.

**Housekeeping first, per the standing process note.** `list_pull_requests`
returned **seventeen** open PRs (#107-#127), none merged since #105
(2026-10-29 — now over three weeks / ~48 scheduled runs with nothing
landing). Six legs were already red and already covered: `all-quickmart`
(#115), `all-mybigorder` (#114/#123), `wc-jojabo-ke` (#108/#111),
`wc-pixels-ke` (#121, deprecation), `wc-armco-ke` (#112, no fixable
signature, unresolved since 2026-09-29), `wc-nextbuy-ke` (#113/#122/#124).
Pulled the freshest log for each and confirmed byte-for-byte match with
what those PRs already document — not re-filed.

**New this pass: `all-xiaomi`.** Green through `44693189832` (2026-11-20
07:11), then failed on every one of the 5 most recent runs
(`44809608161` → `45061761320`). Every failure is `ScraperYieldTooLow:
xiaomi-ke: yielded ZERO listings but had 110 on record` with **zero
diagnostic output before it** — `scrapers/merchants/xiaomi.py`'s own
`_fetch()` predates the shared `fetch_wc_store_catalog` helper it
inspired (see that module's docstring) and never picked up its page-1
diagnostic prints, so a GET exception, an HTTP error status, a JSON
parse failure and an empty-catalog response were all silently
indistinguishable from each other and from a legitimately-finished
pagination loop. Same structural blind spot this file's history already
named for mybigorder-ke and nextbuy-ke before their diagnostics landed.

Not guessing a `client_type` fix with zero visibility into which of the
four silent branches is firing — that's exactly the blind flip this
task's own brief warns against. Added the same page-1 diagnostic prints
`fetch_wc_store_catalog` already uses (GET-exception class+message, HTTP
status + body head, JSON-parse failure + body head, empty-products
notice) to `xiaomi.py`'s own `_fetch()`. No behavior change — this only
makes the real signature visible on the next scheduled run so a real fix
(or deprecation call) can follow with evidence behind it, not a guess.

`phonesstore-ke` failed exactly once in the 6-run window (green on the
other 5) — noise, per the standing megatech-ke lesson: a single red run
with no second data point isn't a pattern.

**The backlog is the recurring finding, not any one merchant.** This is
now the sixth consecutive scheduled pass (#116, #119, #120, #121, #124,
and now this one) to report the same thing: diagnosis keeps landing
correctly and on schedule, but nothing has merged in three weeks.
Recommend an operator work through the backlog in dependency order —
diagnostic-only PRs first (#109, #111, #112, #113, this one), then the
live fixes with repeated-pattern evidence (#108, #115, #118 after
re-verifying it against current CI — it recovered without merging),
#121's deprecation, #122/#123's escalations, then the docs PRs — before
it grows past seventeen. Kept this write-up at summary level (no exact
body-head markup quoted) per the same reasoning that moved this log out
of a committed file in the first place.

**Verification.** `python3.13 -m pytest -q` — all tests pass.
`python3.13 -m ruff check scrapers/ tests/` — clean. Both run with the
`xiaomi.py` diagnostic change applied, before opening the PR.

## 8an. Scheduled triage — nothing left to diagnose, eighteen PRs now unmerged for a month (2026-11-25)

No `DATABASE_URL` in this environment; signal came entirely from the
`scrape.yml` matrix on GitHub Actions. Covered the last 5 completed
scheduled runs (`45061761320` → `45500663674`, 2026-11-22 19:36 →
2026-11-24 22:24 UTC).

**Every red leg this pass already has an open, clean, mergeable PR against
it, re-confirmed byte-for-byte against this pass's own log pulls:**

| Leg | Signature this pass | Covered by |
|---|---|---|
| `all-quickmart` | `curl_cffi.requests.exceptions.HTTPError: HTTP Error 403` on the session-bootstrap GET, 5/5 runs | #115 (cffi → playwright-stealth) |
| `all-xiaomi` | `ScraperYieldTooLow`, zero diagnostic output, 5/5 runs | #129 (diagnostics-only; root cause still open by design) |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on every one of 10 categories, plain httpx, 5/5 runs | #123 (`PoliteClient` → `CffiPoliteClient`) |
| `wc-jojabo-ke` | `RetryError[HTTPError]` on the cffi client itself (not httpx's `HTTPStatusError` — cffi has stopped holding), 5/5 runs | #108 (cffi → playwright-stealth) |
| `wc-pixels-ke` | Real HTTP 200, body is a host-level `<title>Website Suspended</title>` placeholder on every leaf, 5/5 runs | #121 (deprecate — hosting account suspended, not a bot block) |
| `wc-armco-ke` | Same non-WooCommerce JS-build-tooling shell (real 200, no `wp-content`, no challenge markup) documented continuously since 2026-09-29 — now 9+ weeks, still no fixable `client_type` signature and no DNS/network-layer deprecation match | #112 (diagnostic snippet widening only; no fix exists to open) |
| `wc-nextbuy-ke` | `RetryError[HTTPStatusError]` on the default `polite` client, 5/5 runs — the TLS-fingerprint signature #122 targets | #122 (cffi) |
| `health` | Not independent — exits 1 by design reporting the 7 active-but-stale merchants above (plus `naivas-ke`, see below) | n/a, by design |

No new PR opened for any of these — doing so would be a nineteenth
corroboration of diagnoses that have each already survived 2-4
independent re-verification passes (§8al, §8am, and now this one) without
the underlying signature changing. `wc-armco-ke` remains the one leg with
genuinely no actionable fix: non-WooCommerce markup, a real 200, no TLS
or JS-challenge signature either client_type lever addresses, and DNS/HTTP
both fine — the deprecation bar doesn't clear either. That conclusion is
unchanged since §8u (2026-09-29); nothing here moves it.

**`naivas-ke` is stale (208.3h in the `health` job's table) despite its
matrix leg running green every cycle** — already the subject of #127
(diagnostics-only, unmerged). Not re-diagnosed; flagging only because it's
easy to miss in a leg-status scan since it never shows red.

**The actual finding this pass, same as the last four: the backlog, not
the diagnosis.** `gh api repos/WambuaSimon/pricekenya/pulls?state=open`
returns **eighteen** open PRs (#107-#129), spanning 2026-10-31 through
2026-11-23. Nothing has merged since #105 on 2026-10-29 — **27 days, ~54
scheduled scrape runs**, with every fix sitting ready and unapplied the
entire time. Four prior passes (§8ah/#116, §8ai/#119, §8aj/#120,
§8al/#124) already said this; repeating it a fifth time in the doc log
changes nothing on its own, so this section exists mainly to hand the
next reader (human or agent) an up-to-date, ordered list rather than to
re-argue the point:

1. **Deprecations first** (shrink the backlog, no runtime behavior to
   verify): #121 (pixels-ke).
2. **Config-only escalations** (one `client_type` line + one workflow
   line each): #108 (jojabo-ke), #115 (quickmart-ke), #122 (nextbuy-ke),
   #123 (mybigorder-ke).
3. **Diagnostics-only, zero behavior change, safe to merge any time**:
   #109, #111, #112, #113, #114, #127, #129. (#107 and #113 target the
   same nextbuy-ke snippet-widening at different sizes — check for overlap
   before merging both.)
4. **Stale — do not merge without re-verifying first**: #118
   (techstore-ke escalation; §8al found techstore-ke recovered on its own
   before #118 landed — merging it now would flip a currently-healthy leg
   to playwright-stealth for no reason).
5. **Docs**: #116, #119, #120, #124, and this one all insert at the same
   CONTEXT.md anchor point — expect a one-line conflict merging more than
   one; take them in creation order (#116 → #119 → #120 → #124 → this).

`python -m pytest -q` and `python -m ruff check scrapers/ tests/` both
clean on `main` as of this pass — no code changed, this is a documentation
PR only.

## 8ao. Scheduled triage — same seven legs, two new wrinkles, backlog now nineteen PRs (2026-11-27)

No `DATABASE_URL` in this environment; signal came entirely from the
`scrape.yml` matrix on GitHub Actions (`gh run view --json jobs` for
per-leg status, `gh api .../actions/jobs/<id>/logs` for log content — both
worked directly this pass, no `403` on the Azure blob redirect this time).

Covered the last 4 completed scheduled runs (`45576804817` → `45898455307`,
2026-11-25 08:30 → 2026-11-26 21:29 UTC).

## 8ap. Scheduled triage — same eight merchants, jojabo's blip didn't hold, backlog now twenty PRs (2026-12-01)

No `DATABASE_URL` in this environment, so signal came entirely from the
`scrape.yml` matrix on GitHub Actions (`gh run view --json jobs` for
per-leg status, `gh api .../actions/jobs/<id>/logs` for log content).
Also tried `dig`/direct `curl` against the merchant domains this task's own
brief recommends for DNS/network verification — both are unavailable in
this environment (no `dig` binary; direct HTTPS to merchant domains is
refused by the egress proxy with `403`, since only an allow-listed set of
hosts is reachable). All diagnosis below is CI-log-only, same constraint
prior passes already operated under.

Covered the last 4 completed scheduled runs (`46557528064` → `46237807958`,
2026-11-29 07:23 → 2026-12-01 01:58 UTC).

**Every persistently-red leg this pass already has an open, clean,
mergeable PR against it, re-confirmed byte-for-byte against this pass's own
log pulls:**

| Leg | Signature this pass | Covered by |
|---|---|---|
| `all-quickmart` | `RetryError[HTTPError]` on `curl_cffi`, 4/4 runs | #115 (cffi → playwright-stealth) |
| `all-xiaomi` | `ScraperYieldTooLow`, zero diagnostic output, 4/4 runs | #129 (diagnostics-only; root cause still open by design) |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on every one of 10 categories, plain httpx, 4/4 runs | #123 (`PoliteClient` → `CffiPoliteClient`) |
| `wc-pixels-ke` | Real HTTP 200, body is the host-level `<title>Website Suspended</title>` placeholder on every leaf, 4/4 runs | #121 (deprecate — hosting account suspended) |
| `wc-armco-ke` | Real HTTP 200, non-WooCommerce JS-rendered shell (no `wp-content`, no challenge markup) on every leaf, 4/4 runs; `kettles` again additionally threw `RetryError[HTTPStatusError]` on its second URL | #112 (diagnostic snippet widening only; no fix exists to open) |
| `wc-nextbuy-ke` | `RetryError[HTTPStatusError]` on the default `polite` client, 4/4 runs | #122 (cffi) |
| `naivas-ke` | Matrix leg green every run; `health` job's own table shows 255.5h stale, climbing from #130's 208.3h | #127 (diagnostics-only, unmerged) |

No new PR opened for any of the above — each is an (N+1)th corroboration of
a diagnosis that has already survived multiple independent re-verification
passes (most recently §8an/#130) with the signature unchanged. `wc-armco-ke`
still clears neither the TLS/JS-challenge playbook nor either deprecation
criterion; unchanged since §8u (2026-09-29).

**Wrinkle 1 — `wc-jojabo-ke` went green.** Red on every run since #108 was
opened (2026-11-05) straight through `45500663674` (2026-11-24 22:24,
confirmed via a 4-run back-check), then **green on the newest run**,
`45898455307` (2026-11-26 21:29) — the `health` job's table shows it
scraped successfully 0.2h before that job ran. This is exactly one data
point after weeks of red, the same "don't act on an unconfirmed recovery"
shape as `techstore-ke`'s self-recovery (flagged in #130, also confirmed
still holding this pass — 0.2h stale in the same `health` table). Not
closing #108/#111 on one green run; left a comment on #108 flagging the
recovery and asking whoever reviews next to re-check before merging a
`client_type` escalation the leg may no longer need.

**Wrinkle 2 — `wc-nairobilaptops-ke`, a new single-run failure with a
textbook signature.** Green on every run checked back through #130's
window, then failed once, on the newest run only (`45898455307`):

```
[wc] nairobilaptops-ke/audio page1 zero cards (status 200, body head): '<!DOCTYPE html> <html lang="en"> <head>   <meta charset="utf8">   ...
<script nonce="...">(function(){setTimeout(function(){window.location.reload();}, 5000);}('
```

— the JS-refresh bot-mitigation shell this codebase's playbook already has
a fix for (`client_type: "playwright-stealth"`, the housewife-ke/megatech-ke
pattern from §8j). One occurrence only, so per the standing megatech-ke
lesson (§8j — don't act on an unconfirmed single-run blip) this is **not**
acted on. Flagging the exact signature match so next pass doesn't have to
re-derive it from scratch if it recurs.

**The backlog, again.** `gh api repos/WambuaSimon/pricekenya/pulls?state=open`
returns **nineteen** open PRs (#107–#130), spanning 2026-10-31 through
2026-11-25. Nothing has merged since #105 on 2026-10-29 — **29 days, ~58
scheduled scrape runs** — with every fix sitting ready and unapplied the
entire time. §8an/#130 already laid out an ordered merge checklist
(deprecation first, then config-only escalations, then diagnostics-only,
with #118 flagged stale); this pass's only addition to that checklist is
that #108 should move to the "re-verify before merging" bucket alongside
#118, for the same reason. Not repeating the full checklist a sixth time.

`python3.13 -m pytest -q` — all tests pass. `python3.13 -m ruff check
scrapers/ tests/` — clean. No code change accompanies this write-up.
| `all-quickmart` | Raw uncaught `curl_cffi.requests.exceptions.HTTPError: HTTP Error 403` on the session-bootstrap GET (`/4301`), 4/4 runs | #115 (cffi → playwright-stealth) |
| `all-xiaomi` | `ScraperYieldTooLow`, zero diagnostic output before it, 4/4 runs | #129 (diagnostics-only; root cause still open by design) |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on every one of 10 categories, plain httpx, 4/4 runs | #123 (`PoliteClient` → `CffiPoliteClient`) |
| `wc-jojabo-ke` | `RetryError[HTTPError]` on `curl_cffi`, every leaf, 4/4 runs | #108 (cffi → playwright-stealth) + #111 (RetryError-unwrap diagnostic) |
| `wc-pixels-ke` | Real HTTP 200, body is the host-level `<title>Website Suspended</title>` placeholder, every leaf, 4/4 runs | #121 (deprecate — hosting account suspended) |
| `wc-armco-ke` | Real HTTP 200, non-WooCommerce JS-build-tooling shell (300-char head still inconclusive — no challenge marker, no SPA marker visible within the truncation), every leaf, 4/4 runs | #112 (diagnostic snippet widening only; no fix exists to open) |
| `wc-nextbuy-ke` | `RetryError[HTTPStatusError]` on the default `polite` client, `phones` leg, 4/4 runs | #122 (cffi) |
| `naivas-ke` (matrix leg green) | `health`'s own table: `naivas-ke active 214 202 2026-11-16 07:11 UTC 355.9h STALE` — up from 110.2h when #127 was opened (2026-11-21) and 255.5h/208.3h in §8an/§8ao's checks. Matrix leg has been `success` every run this whole span; the staleness climb while the leg stays green is itself the confirmation of #127's diagnosis (per-category `_consume(..., check_yield=False)` means a total silent failure never trips `ScraperYieldTooLow`). | #127 (diagnostics-only, unmerged) |

No new PR opened for any of the above — each is an (N+1)th corroboration of
a diagnosis that has already survived multiple independent re-verification
passes, signature unchanged.

**Resolved wrinkle: `wc-jojabo-ke`'s §8ao green run did not hold.** §8ao
(2026-11-27) flagged one green run after weeks of red on #108's target
signature and declined to act on a single data point. This pass's window
starts two days after that and jojabo is back to `RetryError[HTTPError]`
on `cffi`, 4/4 runs — the same signature #108 already fixes. Read as
confirmation the green run was a blip, not a recovery; #108 should not be
held back any further on that basis. (`wc-nairobilaptops-ke`'s single-run
blip from §8ao, by contrast, has not recurred in this window — consistent
with it having been noise, per the standing megatech-ke lesson.)

**The backlog, again.** `gh api repos/WambuaSimon/pricekenya/pulls?state=open`
returns **twenty** open PRs (#107–#131), spanning 2026-10-31 through
2026-11-27. Nothing has merged since #105 on 2026-10-29 — **33 days, ~66
scheduled scrape runs** — with every fix sitting ready and unapplied the
entire time. Not repeating the full ordered merge checklist again (see
§8an/#130, reconfirmed unchanged by every pass since); the only change
this pass makes to it is removing `wc-jojabo-ke`/#108 from the
"re-verify before merging" bucket §8ao placed it in, since this pass is
that re-verification and it confirms the fix is still needed.

## 8aq. Scheduled triage — same eight legs, nothing new, backlog now 21 PRs / 35 days unmerged (2026-12-03)

No `DATABASE_URL` in this environment (no DB access), and no `dig`/direct
HTTPS to merchant domains either (egress proxy refuses non-allow-listed
hosts) — signal is CI-log-only via `gh run list --workflow=scrape.yml` and
`gh api .../actions/jobs/<id>/logs`, same constraint every prior pass in
this chain has operated under.

Covered the last 4 completed scheduled runs (`46306752557` → `46864955866`,
2026-11-29 20:29 → 2026-12-02 10:48 UTC).

**Every persistently-red leg this pass already has an open, clean,
mergeable PR against it, re-confirmed byte-for-byte against this pass's
own fresh log pulls — nothing re-filed:**

| Leg | Signature this pass (4/4 runs) | Covered by |
|---|---|---|
| `all-quickmart` | Uncaught `curl_cffi.requests.exceptions.HTTPError: HTTP Error 403` on the session-bootstrap GET | #115 (cffi → playwright-stealth) |
| `all-xiaomi` | `ScraperYieldTooLow`, no diagnostic print before it | #129 (diagnostics-only; root cause still open) |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on plain httpx, every category | #123 (→ cffi) |
| `wc-jojabo-ke` | `RetryError[HTTPError]` on `curl_cffi`, every leaf | #108 (cffi → playwright-stealth) + #111 (diagnostic) |
| `wc-pixels-ke` | Real HTTP 200, body is the host-level `<title>Website Suspended</title>` placeholder, every leaf | #121 (deprecate — hosting suspended) |
| `wc-armco-ke` | Real HTTP 200, same non-WooCommerce JS-build-tooling shell documented since §8u (2026-09-29) | #112 (diagnostic widening only; no fixable signature exists) |
| `wc-nextbuy-ke` | `RetryError[HTTPStatusError]` on the default `polite` client, `phones` leg | #122 (→ cffi) |
| `naivas-ke` (matrix leg green) | `health`'s table, run `46864955866`: `naivas-ke active 214 202 2026-11-16 07:11 UTC 388.8h STALE` — up from 355.9h at §8ap (2026-12-01). Leg stays `success` every run; staleness keeps climbing, which is itself the ongoing confirmation of #127's diagnosis. | #127 (diagnostics-only, unmerged) |

**The backlog is the only thing that changed, and it got worse.**
`gh api repos/WambuaSimon/pricekenya/pulls?state=open` returns **21** open
PRs (#107–#132), every one `mergeable_state: clean` — there is no technical
blocker, no conflict, nothing to resolve; they are simply unreviewed.
Nothing has merged since #105 on 2026-10-29 — **35 days, ~70 scheduled
scrape runs**. The `health` job's own readout from this pass's newest run
(`46864955866`, job `143445330736`) puts a number on the cost of that:

```
BROKEN: 8 active merchant(s) stale > 30h
  armco-ke      1528.4h STALE (29 listings)
  nextbuy-ke    1397.3h STALE (78 listings)
  mybigorder-ke  725.0h STALE (237 listings)
  quickmart-ke   639.3h STALE (553 listings)
  pixels-ke      436.8h STALE (50 listings)
  naivas-ke      388.8h STALE (214 listings)
  xiaomi-ke      292.1h STALE (110 listings)
  jojabo-ke      122.7h STALE (68 listings)
Total: 55 merchants | 8 BROKEN | 25 stale overall | 7 parked | 13 deprecated | 1 never scraped
```

armco-ke and nextbuy-ke are each past 1,400–1,500 hours (58–64 days) stale
despite ready, clean fixes/escalations sitting in #122 and (for armco) the
honest absence of a fixable signature at all. This isn't a diagnosis gap
any more — it's a review/merge gap. Repeating the recommendation every
pass since §8ah (#116) has made: an operator should work through the
#107–#132 backlog (docs-only PRs can merge trivially; the merchant-fix
PRs are each a one- or two-line `client_type` change) before the next
triage pass, or this section will keep re-confirming the same evidence
indefinitely without anything actually recovering.

No new PR opened for any merchant this pass — every red leg is already
covered by an accurate, unmerged PR, and this task's own brief is explicit
that corroboration is not a reason to re-file.

`python3.13 -m pytest -q` — all tests pass, no code changed. `python3.13
-m ruff check scrapers/ tests/` — clean. Docs-only change.

## 8ar. Scheduled triage — same eight legs, every one already fixed and unmerged (2026-12-05)

Numbered §8ar, not §8k — the task brief for this pass said to continue
from §8j, but §8j was the last section written before OPERATIONS.md itself
was untracked (2026-10-26). Sections §8k–§8ag lived there and are only in
git history now; §8ah onward moved into this file as separate docs PRs
(#116, #119, #120, #124, #130, #131, #132, #133), none merged. §8aq (#133,
2026-12-03) is the newest already on `main`'s PR list, so this section
continues that chain instead of starting a conflicting §8k.

No `DATABASE_URL` in this environment and no general web egress (the agent
proxy refuses `dns.google`/`cloudflare-dns.com` and any other host not on
its allowlist with `403 Forbidden (agent proxy: no rule or network setting
allows this host)` — confirmed this pass, not assumed). Signal is entirely
`gh run list --workflow=scrape.yml` / `gh api .../actions/jobs/<id>/logs`,
same constraint every prior pass in this chain has operated under. One
thing this environment *does* have that some prior passes didn't: the
`health` job's own stdout (it runs with `DATABASE_URL` as a GH secret) —
pulling its log gives the DB-backed staleness table without needing direct
DB access.

Covered the last 4 completed scheduled runs (`46557528064` → `47343649561`,
2026-12-01 01:58 → 2026-12-04 13:25 UTC), cross-checked against two more
before that (`46306752557`, `46380504430`) for persistence. Re-pulled the
actual log line for every red leg rather than trusting matrix color.

**Every one of this pass's findings was independently re-derived first,
then found to already have an open, clean, mergeable PR against it.**
Nothing re-filed:

| Leg | This pass's signature (6/6 runs unless noted) | Already covered by |
|---|---|---|
| `all-quickmart` | `curl_cffi.requests.exceptions.HTTPError: HTTP Error 403` on the session-bootstrap GET, uncaught — not the woocommerce diagnostic path, quickmart's own `_fetch_electronics` | #115 (`cffi` → `playwright-stealth` in `quickmart.py` + Chromium gate) |
| `all-xiaomi` | `ScraperYieldTooLow: xiaomi-ke: yielded ZERO listings but had 110 on record`, zero diagnostic output before it — `_fetch`'s `except Exception: return` (xiaomi.py:158-159) swallows the real error silently, same blind spot §8h/§8i already fixed in `woocommerce.py`/`wc_store_api.py` but never ported here | #129 (adds the same page1-diagnostic print pattern; root cause still unknown by design — not a guessed fix) |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on the default `PoliteClient` (plain httpx), every one of the 9 categories, every run | #123 (`PoliteClient` → `CffiPoliteClient`) |
| `wc-jojabo-ke` | `RetryError[HTTPError]` — **curl_cffi's own error class**, not httpx's — on every leaf. #104 (merged 2026-10-29) already escalated this merchant `polite`→`cffi` once; this is a second escalation past that | #108 (`cffi` → `playwright-stealth` + Chromium gate) + #111 (unwraps the `RetryError` wrapper in the diagnostic so the underlying exception is visible without cross-referencing tenacity internals) |
| `wc-pixels-ke` | Real HTTP 200, every leaf's body head is byte-for-byte `<title>Website Suspended</title>` (a hosting-level placeholder, not merchant markup) | #121 (deprecate — not a bot block, the hosting account is suspended) |
| `wc-armco-ke` | Real HTTP 200, same non-WooCommerce JS-build-tooling shell body documented since §8u (2026-09-29, in OPERATIONS.md history) — no `wp-content`, no TLS-fingerprint 403, no `window.location.reload`. `kettles` leg additionally threw a bare `RetryError[HTTPStatusError]`, the same recurring wrinkle every pass since has noted | #112 (widens the diagnostic snippet only — still no fixable `client_type` signature and still no DNS/network-layer deprecation match; **not re-diagnosed, not guessed at**, per this task's own standing rule) |
| `wc-nextbuy-ke` | `RetryError[HTTPStatusError]` on the default `polite` client, `phones` leg, no "cards matched" messages anywhere in 6 straight runs (a full week) — this is the TLS-fingerprint signature, not the Astra-theme selector-drift signature §8ab–§8ad spent four passes resolving in the other direction | #122 (`client_type: "cffi"`) |
| `naivas-ke` | Matrix leg (`all-naivas`) stays green — the break is invisible to CI conclusion. `health`'s own table (below) is the only place it shows up | #127 (diagnostics-only `print`, same blind-spot pattern as xiaomi-ke; root cause still open) |

**The backlog, pulled fresh this pass:** `gh api repos/WambuaSimon/pricekenya/pulls?state=open` returns **22** open PRs (#107–#133), every one `mergeable_state: clean` / `mergeable: true` against current `main` — there is no technical blocker on any of them. Nothing has merged since #105 on 2026-10-29: **37 days, ~74 scheduled scrape runs.** The `health` job's own stdout from this pass's newest run (`47343649561`, job `145126851834`) puts a number on what that costs:

```
BROKEN: 8 active merchant(s) stale > 30h
  armco-ke       1579.2h STALE (29 listings)
  nextbuy-ke     1448.1h STALE (78 listings)
  mybigorder-ke   775.8h STALE (237 listings)
  quickmart-ke    690.1h STALE (553 listings, 271 live)
  pixels-ke       487.6h STALE (50 listings)
  naivas-ke       439.6h STALE (214 listings)
  xiaomi-ke       342.9h STALE (110 listings)
  jojabo-ke       173.4h STALE (68 listings)
Total: 55 merchants | 8 BROKEN | 25 stale overall | 7 parked | 13 deprecated | 1 never scraped
```

armco-ke and nextbuy-ke are each past 1,400–1,600 hours (58–66 days)
stale. armco-ke has no available fix in this codebase (confirmed again
this pass); every other merchant on this list has a ready, tested,
one-to-several-line fix sitting in a clean PR, and has had one for between
1 and 5 weeks.

**This is not a diagnosis gap. Every triage pass since §8ah (2026-11-11,
#116) has reached the same conclusion and recorded it:** the fixes are
correct, they don't conflict with `main`, and nothing is merging them.
Repeating the recommendation a ninth time: an operator needs to work
through #107–#133 directly — most are a one- or two-line `client_type`
change or a docs-only addition — rather than wait for a tenth scheduled
pass to re-confirm evidence that hasn't moved since mid-November. Note for
whoever does the merge: several of the diagnostic-widening PRs (#109,
#111, #112, #113, #114) touch the same functions in
`scrapers/common/woocommerce.py` and were opened days apart against
`main` directly — each shows `mergeable: true` in isolation, but merging
one may require re-resolving the others against the result rather than
merging all as-is in PR-number order.

Two legs showed a single-run blip and recovered on their own: `wc-quest-ke`
(`cancelled` once, a fail-fast cascade behind another leg's failure, not a
real break) and `patabay-ke` (`failure` once, green immediately before and
after). Both confirmed healthy in the `health` table above (22.5h and
0.2h respectively) — noise, not acted on, per the standing megatech-ke
lesson against reacting to an unverified blip.

No new PR opened this pass — every finding was already filed. No scraper
code changed, so `python -m pytest -q` (all pass) and `python -m ruff
check scrapers/ tests/` (clean) were verified against unmodified `main`.

## 8as. Scheduled triage — same eight legs confirmed again, backlog now 23 PRs / 39 days (2026-12-07)

Numbered §8as, continuing the chain §8ar (#134, 2026-12-05) started: §8k–§8ag
live only in `OPERATIONS.md`'s git history (untracked since 2026-10-26),
and §8ah onward exist only as separate unmerged docs PRs (#116, #119, #120,
#124, #130, #131, #132, #133, #134) against this file — none merged, so
`main`'s copy of this file still ends at §8.

No `DATABASE_URL` and no general web egress in this environment (confirmed
again this pass — the agent proxy returns `403` for every host not on its
allowlist). Signal is entirely `gh run list --workflow=scrape.yml` and
`gh api .../actions/jobs/<id>/logs`, plus the `health` job's own stdout
(it runs with `DATABASE_URL` as a GH secret, so its DB-backed staleness
table is readable without DB access of this session's own).

Covered the last 4 scheduled runs (`47495429460` → `47697873215`,
2026-12-05 07:42 → 2026-12-06 20:28 UTC), cross-checked against 4 more
before that (`46557528064` → `47343649561`) for persistence. Re-pulled the
actual log line for every red leg rather than trusting matrix color, per
the fail-fast-cascade lesson §8k/§8m/§8o documented (a `cancelled` leg can
be hiding behind a different leg's real failure).

**Same eight legs as §8ar, independently re-confirmed from fresh logs
first, then checked against the open PR backlog — nothing re-filed:**

| Leg | This pass's signature (4/4 runs) | Already covered by |
|---|---|---|
| `all-quickmart` | `curl_cffi.requests.exceptions.HTTPError: HTTP Error 403` on the session-bootstrap GET in `quickmart.py`'s own `_fetch_electronics`, uncaught | #115 |
| `all-xiaomi` | `ScraperYieldTooLow: xiaomi-ke: yielded ZERO listings but had 110 on record`, zero diagnostic output before it | #129 |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on the default `PoliteClient`, every category, every run | #123 |
| `wc-jojabo-ke` | `RetryError[HTTPError]` (curl_cffi's own class) on every leaf | #108 + #111 |
| `wc-pixels-ke` | Real HTTP 200, body head byte-for-byte `<title>Website Suspended</title>` | #121 (deprecate) |
| `wc-armco-ke` | Real HTTP 200, same non-WooCommerce JS-build-tooling shell body since §8u — no fixable `client_type` signature | #112 (diagnostic widen only; root cause still open) |
| `wc-nextbuy-ke` | `RetryError[HTTPStatusError]` on the default `polite` client, `phones` leg, no "cards matched" anywhere in 4 straight runs | #122 |
| `naivas-ke` | Matrix leg (`all-naivas`) stays green in every run checked — the break is invisible to CI conclusion; only `health`'s DB-backed table shows it | #127 (diagnostics-only; root cause still open) |

Spot-checked PRs #115, #108, #121, #122, #123 against this pass's own log
pulls (not just title text) — every quoted log line, exception class and
prior-listing count matches exactly, and `gh api .../pulls/<n>` reports
`mergeable_state: clean` / `mergeable: true` for all nine PRs above against
the current `main` tip. Confirmed they're not stale before relying on them.

**One new signal, not yet actionable.** `wc-fivestar-ke` was green through
`47495429460` (2026-12-05 07:42), then `cancelled` in the next two runs
(`47565524848`, `47623035650` — both cascade-masked behind the eight legs
above failing earlier in the same matrix, per the standing fail-fast
mechanism), then a genuine `failure` in the newest run (`47697873215`,
job `146235093854`): a mix of `zero cards (status 200, ...)` (body cut at
the current 300-char snippet — too short to tell if it's a bot-mitigation
shell) and bare `ReadTimeout`/`HTTPStatusError` across different categories
in the same run, which doesn't cleanly match any single signature in the
playbook. This is one genuine data point, not a confirmed pattern — per
the megatech-ke lesson (§8j) against reacting to an unverified run, left
as noise for now. If it recurs next pass, start with a wider diagnostic
snippet (same fix class as #112/#113) before guessing at a `client_type`
change.

**The backlog, pulled fresh this pass:** 23 open PRs (`#107, #108, #109,
#111-116, #118-124, #127, #129-134`), every one `mergeable_state: clean`
against current `main`. Nothing has merged since #105 on 2026-10-29 —
**39 days, ~78 scheduled scrape runs.** The `health` job's own stdout from
this pass's newest run (`47697873215`, job `146254030856`):

```
BROKEN: 8 active merchant(s) stale > 30h
  armco-ke       1633.8h STALE (29 listings)
  nextbuy-ke     1502.7h STALE (78 listings)
  mybigorder-ke   830.5h STALE (237 listings)
  quickmart-ke    744.7h STALE (553 listings)
  pixels-ke       542.3h STALE (50 listings)
  naivas-ke       494.3h STALE (214 listings)
  xiaomi-ke       397.5h STALE (110 listings)
  jojabo-ke       228.1h STALE (68 listings)
```

Every one of these numbers is larger than §8ar recorded 2 days ago — the
gap is actively widening, not holding steady.

**Not a diagnosis gap, a merge gap.** This is the ninth consecutive
scheduled pass since §8ah (2026-11-11, #116) to independently re-derive
the same root causes and find them already filed. The fixes are small
(mostly a one-line `client_type` change or a diagnostic-only print) and
`mergeable: true` in isolation, but merging them is not this task's scope
— it needs an operator to work through #107-#134 directly. Flagging again,
per the standing note in §8ar, that #109/#111/#112/#113/#114 touch the
same functions in `scrapers/common/woocommerce.py` and were opened
separately against `main`, so merging one will likely require
re-resolving the others rather than merging all in PR-number order.

No new PR opened this pass — every finding was already filed, and the one
new signal (`wc-fivestar-ke`) isn't yet confirmed enough to act on. No
scraper code changed, so `python -m pytest -q` (all pass) and `python -m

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

## 8au. Scheduled triage — eleventh consecutive pass, same eight legs, backlog now 25 PRs / 43 days (2026-12-11)

Continuing the chain §8at (#136, 2026-12-09) started. No `DATABASE_URL` and

## 8av. Scheduled triage — twelfth consecutive pass, same eight legs, backlog now 26 PRs / 49 days (2026-12-17)

Continuing the chain §8au (#137, 2026-12-11) started. No `DATABASE_URL` and

## 8aw. Scheduled triage — thirteenth consecutive pass, same eight legs, backlog now 27 PRs / 51 days (2026-12-19)

Continuing the chain §8av (#138, 2026-12-17) started. No `DATABASE_URL` and
no general web egress in this environment (unchanged from every prior
pass). Signal is entirely `gh run list --workflow=scrape.yml`, `gh api
.../actions/jobs/<id>/logs`, and the `health` job's own DB-backed stdout.

Covered the last 4 completed scheduled runs (`47966887160` → `48460737676`,
2026-12-08 01:57 → 2026-12-10 02:58 UTC), plus the two runs before that for
context. Pulled the actual log line for every red leg in the newest run
rather than trusting matrix color.

**All eight legs are unchanged from §8at — re-confirmed, not re-filed:**

| Leg | This pass's signature (run `48460737676`, 2026-12-10 02:58) | Already covered by |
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
Covered the last 4 completed scheduled runs (`49207505132` → `49904008386`,
2026-12-14 03:45 → 2026-12-16 21:02 UTC). Pulled the actual log line for
every red leg in the newest run rather than trusting matrix color.

**All eight legs are unchanged from §8au — re-confirmed, not re-filed:**

| Leg | This pass's signature (run `49904008386`, 2026-12-16 21:02) | Already covered by |
|---|---|---|
| `all-quickmart` | `curl_cffi.requests.exceptions.HTTPError: HTTP Error 403` on the session-bootstrap GET, wrapped in `tenacity.RetryError` | #115 |
| `all-xiaomi` | `ScraperYieldTooLow: xiaomi-ke: yielded ZERO listings but had 110 on record`, still zero diagnostic output before it | #129 |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on every category (`mobile-phones-2nrkr`, `tablets-krf7b`, `phone-accessories-n24ys`, `laptops-vw5gf`, `televisions-u1yat`, `cameras-safbg`...) | #123 (+ #114) |
| `wc-pixels-ke` | Every leaf logs `RetryError[ConnectError]` — up from the `<title>Website Suspended</title>` 200-with-body signature §8au recorded; the host is no longer answering at all, consistent with the hosting-suspension deprecation case getting worse, not better | #121 (deprecate) |
| `wc-armco-ke` | Real HTTP 200, zero cards on every leaf. Body head is now `<html lang="en" class="theme-christmas" data-season-until="1798750800000">` — the merchant's seasonal theme swap changed the markup but it's still the same non-WooCommerce JS-build-tooling shell since §8u, no fixable `client_type` signature | #112 (diagnostic widen only; root cause still open) |
| `wc-nextbuy-ke` | `RetryError[HTTPStatusError]` on the `phones` leg, 3 occurrences before the yield-too-low raise — matches PR #122's TLS-fingerprint signature, zero recurrence of the older selector-drift signature | #122 (+ #107/#113) |
| `wc-fivestar-ke` | Mixed `RetryError[ReadTimeout]` and `RetryError[HTTPStatusError]` across leaves (`audio`, `blenders`, `cameras`...) — still inconclusive which one is primary | #109 (diagnostic widen, generic) |
| `naivas-ke` | Matrix leg stays green (`scrape (all-naivas)`: success in all 4 runs this pass); only the `health` job's DB-backed table shows it stale | #127 (diagnostics-only; root cause still open) |

`wc-jojabo-ke` stays resolved — green in all 4 runs checked this pass,
consistent with §8au. #108/#111 remain stale duplicates of the
already-merged #104; still not acted on.

Spot-checked #107, #109, #112, #113, #114, #115, #121, #122, #123, #127,
#129 — all still `mergeable_state: clean` / `mergeable: true` against
current `main`.

**Nothing new this pass.** No merchant crossed from "noise" to "confirmed
broken" or vice versa. `wc-nairobilaptops-ke` failed exactly one of the 4
runs checked (`49904008386` only, green immediately before) — noise, per
the megatech-ke lesson (§8j). The `health` job's own BROKEN table (job
`153848564816`, run `49904008386`) lists the same eight merchants §8au
did, every stale-hours figure larger than six days ago:

```
BROKEN: 8 active merchant(s) stale > 30h
  armco-ke       1874.6h STALE (29 listings)
  nextbuy-ke     1743.5h STALE (78 listings)
  mybigorder-ke  1071.2h STALE (237 listings)
  quickmart-ke    985.5h STALE (553 listings)
  pixels-ke       783.0h STALE (50 listings)
  naivas-ke       735.0h STALE (214 listings)
  xiaomi-ke       638.3h STALE (110 listings)
  fivestar-ke     253.6h STALE (252 listings)
```

**The backlog, pulled fresh this pass:** 26 open PRs (`#107-#137`, minus
the same handful of closed duplicates prior passes already named —
#108/#111/#117/#125/#126/#128). Nothing has merged since #105 on
2026-10-29 — **49 days, ~98 scheduled scrape runs.**

**Still not a diagnosis gap, a merge gap — now in its twelfth consecutive
pass.** This is the twelfth scheduled pass since §8ah (2026-11-11, #116) to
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
| `wc-pixels-ke` | Real HTTP 200, body head still `<title>Website Suspended</title>` byte-for-byte | #121 (deprecate) |
| `wc-armco-ke` | Real HTTP 200, same non-WooCommerce JS-build-tooling shell since §8u (`<!doctype html>...<meta name="google-site-verification"...`), no fixable `client_type` signature | #112 (diagnostic widen only; root cause still open) |
| `wc-nextbuy-ke` | `RetryError[HTTPStatusError]` on the default `polite` client, `phones` leg | #122 (+ #107/#113) |
| `wc-fivestar-ke` | Real HTTP 200, body head still cuts off inside `<head>` (`<meta http-equiv="Cache-control" content="no-cache">...`) before any `<script>` tag could appear — same blind spot §8at flagged | #109 (diagnostic widen, generic) |
| `naivas-ke` | Matrix leg stays green (`scrape (all-naivas)`: success in all 4 runs this pass); only the `health` job's DB-backed table shows it stale | #127 (diagnostics-only; root cause still open) |

Spot-checked #107, #109, #112, #114, #115, #121, #122, #123, #127, #129 —
all still `mergeable_state: clean` / `mergeable: true` against current
`main`.

`wc-jojabo-ke` stays resolved — green in all 4 runs checked this pass,
consistent with §8at. #108/#111 remain stale duplicates of the
already-merged #104; still not acted on, since this pass didn't open
either of them.

**Nothing new this pass.** No merchant crossed from "noise" to "confirmed
broken" or vice versa. The `health` job's own BROKEN table (job
`148889757898`, run `48460737676`) lists the same eight merchants §8at
did, every stale-hours figure larger than two days ago:

```
BROKEN: 8 active merchant(s) stale > 30h
  armco-ke       1712.5h STALE (29 listings)
  nextbuy-ke     1581.4h STALE (78 listings)
  mybigorder-ke   909.1h STALE (237 listings)
  quickmart-ke    823.4h STALE (553 listings)
  pixels-ke       620.9h STALE (50 listings)
  naivas-ke       572.9h STALE (214 listings)
  xiaomi-ke       476.2h STALE (110 listings)
  fivestar-ke      91.5h STALE (252 listings)
```

**The backlog, pulled fresh this pass:** 25 open PRs (`#107-#136`, minus a
few numbers already closed — #108/#111/#117/#125/#126/#128 all superseded
or self-inflicted duplicates per prior passes' notes), still
`mergeable_state: clean` for every one spot-checked. Nothing has merged
since #105 on 2026-10-29 — **43 days, ~86 scheduled scrape runs.**

**Still not a diagnosis gap, a merge gap — now in its eleventh consecutive
pass.** This is the eleventh scheduled pass since §8ah (2026-11-11, #116)
to independently re-derive the same root causes and find them already
filed, correct, and unmerged. The fixes remain small (a one-line
`client_type` change, or a diagnostic-only print) and individually
`mergeable: true`, but merging them is outside this task's scope — it
needs an operator to work through #107-#136 directly, including closing
the stale jojabo-ke duplicates. Repeating the standing note from
§8ar-§8at: #109/#111/#112/#113/#114 all touch the same functions in
`scrapers/common/woocommerce.py` and were opened separately against
`main`, so merging one will likely require re-resolving the others.
work through #107-#137 directly, including closing the stale jojabo-ke
duplicates. Repeating the standing note from §8ar-§8au: #109/#111/#112/
#113/#114 all touch the same functions in `scrapers/common/woocommerce.py`
and were opened separately against `main`, so merging one will likely
require re-resolving the others.

No new fix PR opened this pass — every finding was already filed and
unchanged. No scraper code changed, so `python3.13 -m pytest -q` (all
pass) and `python3.13 -m ruff check scrapers/ tests/` (clean) were
Covered the last 4 completed scheduled runs (`49986787372` → `50352280547`,
2026-12-17 05:49 → 2026-12-18 17:42 UTC) — the four runs after the ones
§8av checked. Pulled the actual log line for every red leg in the newest
run (`50352280547`) rather than trusting matrix color.

**All eight legs are unchanged from §8av — re-confirmed, not re-filed:**

| Leg | This pass's signature (run `50352280547`, 2026-12-18 17:42) | Already covered by |
|---|---|---|
| `all-quickmart` | `curl_cffi.requests.exceptions.HTTPError: HTTP Error 403` on the session-bootstrap GET, wrapped in `tenacity.RetryError` | #115 |
| `all-xiaomi` | `ScraperYieldTooLow: xiaomi-ke: yielded ZERO listings but had 110 on record`, still zero diagnostic output before it | #129 |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on every category (`mobile-phones-2nrkr`, `tablets-krf7b`, `phone-accessories-n24ys`, `laptops-vw5gf`, `televisions-u1yat`...) | #123 (+ #114) |
| `wc-pixels-ke` | Every leaf logs `RetryError[ConnectError]` — unchanged from §8av's "no longer answering at all" signature, hosting still not back | #121 (deprecate) |
| `wc-armco-ke` | Real HTTP 200, zero cards on every leaf. Body head still `<html lang="en" class="theme-christmas" data-season-until="1798750800000">` — same non-WooCommerce JS-build-tooling shell since §8u | #112 (diagnostic widen only; root cause still open) |
| `wc-nextbuy-ke` | `ScraperYieldTooLow` + `RetryError[HTTPStatusError]` on the `phones` leg — matches #122's TLS-fingerprint signature, zero recurrence of the older selector-drift one | #122 (+ #107/#113) |
| `wc-fivestar-ke` | `[wc] fivestar-ke/<leaf> page1 zero cards (status 200, ...)` across `audio`, `blenders`, `cameras`, `cooking` | #109 (diagnostic widen, generic) |
| `naivas-ke` | Matrix leg stays green (`scrape (all-naivas)`: not in the failing-jobs list in any of the 4 runs); only the `health` job's DB-backed table shows it stale | #127 (diagnostics-only; root cause still open) |

`wc-jojabo-ke` and `wc-nairobilaptops-ke` were green in all 4 runs checked
this pass — no recurrence of the single-run `wc-nairobilaptops-ke` blip
§8av already called noise.

**`health` job's BROKEN table, pulled fresh from the newest run**
(job `155379409675`, run `50352280547`) — same eight merchants §8av
listed, every stale-hours figure larger by ~45h (the gap between the two
passes' newest runs):

```
BROKEN: 8 active merchant(s) stale > 30h
  armco-ke       1919.3h STALE (29 listings)
  nextbuy-ke     1788.2h STALE (78 listings)
  mybigorder-ke  1116.0h STALE (237 listings)
  quickmart-ke   1030.2h STALE (553 listings)
  pixels-ke       827.8h STALE (50 listings)
  naivas-ke       779.8h STALE (214 listings)
  xiaomi-ke       683.0h STALE (110 listings)
  fivestar-ke     298.3h STALE (252 listings)
Total: 55 merchants | 8 BROKEN | 26 stale overall | 7 parked | 13 deprecated | 1 never scraped
```

**The backlog, pulled fresh this pass:** 27 open PRs (`#107-#138`, minus
the same closed duplicates prior passes already named —
#108/#111/#117/#125/#126/#128 — which, correction, are not actually
closed: #108 and #111 are still open per `gh api .../pulls?state=open`,
unchanged from §8av's own note that they "remain... not acted on"; only
#117/#125/#126/#128 are closed). Nothing has merged since #105 on
2026-10-29 — **51 days, ~102 scheduled scrape runs.** Spot-checked
#107/#109/#112/#113/#114/#115/#121/#122/#123/#127/#129 again: all still
`mergeable: true` / `mergeable_state: clean` against current `main`.

**Still not a diagnosis gap, a merge gap — now in its thirteenth
consecutive pass.** Every currently-broken leg already has a correct,
unmerged, non-conflicting-with-main fix or diagnostic PR filed, several
dated back to early November. The fixes stay small (a one-line
`client_type` change, a diagnostic-print widen, or a deprecation) and
individually mergeable, but merging them is outside this task's scope —
it needs an operator to work through #107-#138 directly. Repeating the
standing note from §8ar-§8av: #109/#111/#112/#113/#114 all touch the same
functions in `scrapers/common/woocommerce.py` and were opened separately
against `main`, so merging one will likely require re-resolving the
others — resolve them in one sitting rather than one at a time to avoid
N rounds of conflict-fixing.

No new fix PR opened this pass — every finding was already filed and
unchanged, and no scraper code was touched. `python3.13 -m pytest -q`
(all pass) and `python3.13 -m ruff check scrapers/ tests/` (clean) were
verified against unmodified `main`.

## 8ax. Scheduled triage — jojabo-ke breaks with a new signature; the eight-leg backlog hits 53 days / 28 PRs (2026-12-21)

Continuing the chain §8aw (#139, 2026-12-19) started. No `DATABASE_URL` and
no general web egress in this environment — confirmed again this pass:
`socket.gethostbyname_ex` fails even for `google.com`, and `WebFetch`
returns `getaddrinfo ENOTFOUND` for any host outside this session's
network allowlist, so DNS resolution from here cannot distinguish "domain
is dead" from "this sandbox doesn't resolve it." Signal is `gh run list
--workflow=scrape.yml`, `gh api .../actions/jobs/<id>/logs`, and the
`health` job's own DB-backed stdout.

**Housekeeping first, per the §8r process note.** `gh api
repos/WambuaSimon/pricekenya/pulls?state=open` returned **28** open PRs
(#107–#139, several numbers skipped), nothing merged since #105 on
2026-10-29 — **53 days, roughly 106 scheduled runs**. Checked every PR
touching a currently-failing merchant before diagnosing anything below.

Covered the last 4 completed scheduled runs (`50447126049` →
`50655783639`, 2026-12-19 05:08 → 2026-12-20 17:18 UTC) via per-job status,
pulling the actual log line for each red leg rather than trusting matrix
color.

**Seven of eight known legs are unchanged from §8aw — re-confirmed, not re-filed:**

| Leg | This pass's signature (run `50655783639`, 2026-12-20 17:18) | Already covered by |
|---|---|---|
| `all-quickmart` | `tenacity.RetryError: RetryError[<Future ... raised HTTPError>]` on the session-bootstrap GET | #115 |
| `all-xiaomi` | `ScraperYieldTooLow: xiaomi-ke: yielded ZERO listings but had 110 on record`, no diagnostic print before it | #129 |
| `all-mybigorder` | `RetryError[HTTPStatusError]` on every category (`mobile-phones-2nrkr`, `tablets-krf7b`, `phone-accessories-n24ys`, `laptops-vw5gf`, `televisions-u1yat`, `cameras-safbg`, `audio--video-devices-j36yo`, `cooking-appliances-chk77`, `large-appliances-txwkq`, `small-appliances-zf9qd`) | #123 (+ #114) |
| `wc-pixels-ke` | Every leaf logs `RetryError[ConnectError]` — hosting still not back | #121 (deprecate) |
| `wc-armco-ke` | Real HTTP 200, zero cards on every leaf. Body head still `<!doctype html> <html lang="en" class="theme-christmas" data-season-until="1798750800000">` — same non-WooCommerce JS-build-tooling shell since §8u | #112 (diagnostic widen only; root cause still open) |
| `wc-nextbuy-ke` | `ScraperYieldTooLow` + `RetryError[HTTPStatusError]` on the `phones` leg — matches #122's TLS-fingerprint signature | #122 (+ #107/#113) |
| `wc-fivestar-ke` | `[wc] fivestar-ke/<leaf> page1 zero cards (status 200, ...)` across `tvs`, `washers-dryers` and others | #109 (diagnostic widen, generic) |

`naivas-ke` is still DB-stale (827.3h per the `health` job) with a green
matrix leg, unchanged from #127's diagnosis.

**New this pass: `wc-jojabo-ke`, with a signature neither open PR on it targets.**

jojabo-ke was reported green/resolved in §8aw (4/4 runs through
`50352280547`, 2026-12-18 17:42) — `client_type: "cffi"` (landed in #104,
2026-10-29) had been holding since the `HTTPError`-on-cffi escalation
PRs #108 and #111 were filed against it in early November. It then failed
in all 4 runs checked this pass (`50447126049` → `50655783639`,
2026-12-19 05:08 → 2026-12-20 17:18), with a **new** signature on every
leaf, e.g. (job `156307518661`, run `50655783639`):

```
[wc] jojabo-ke/audio page1 GET failed: RetryError: RetryError[<Future ... raised DNSError>]
[wc] jojabo-ke/phones page1 GET failed: RetryError: RetryError[<Future ... raised DNSError>]
ScraperYieldTooLow: jojabo-ke: yielded ZERO listings but had 82 on record.
```

`DNSError` on every leaf, every run, is a different failure class from
either open jojabo-ke PR: #108/#111 both target `HTTPError` (a real HTTP
response under cffi's Chrome TLS impersonation), which has not recurred
once in this window. A `DNSError` from the GitHub Actions runner's own
resolver — a normal-internet-access environment, not this sandbox — means
GHA itself could not resolve `jojabotechnologies.co.ke` to an IP at all,
which is the signature this task's own playbook treats as "domain may be
gone," not a bot-mitigation escalation.

**Could not complete the mandated verification step.** The playbook calls
for `dig +short jojabotechnologies.co.ke @8.8.8.8` and `@1.1.1.1` before
concluding a dead domain. Every DNS/web path available in this environment
is blocked for any host outside its allowlist — confirmed on a
known-live control (`google.com` itself fails to resolve here), so a
failure to resolve `jojabotechnologies.co.ke` from this sandbox would
prove nothing either way. **Not deprecating on this evidence.** The GHA
runner's own 4/4 `DNSError`s are suggestive — GHA has ordinary internet
access and a DNS failure there is not the IP-reputation/TLS-fingerprint
pattern `client_type` fixes — but this task's own brief is explicit that
dig-confirmed NXDOMAIN is the bar, and that bar isn't met from here.

**Recommend:** whoever next runs this triage with real DNS/web egress (or
the operator directly) run `dig +short jojabotechnologies.co.ke @8.8.8.8`
and `@1.1.1.1`. NXDOMAIN at both → deprecate per the established playbook
(remove from `scrape.yml`, `wc_merchants.py`, close #108/#111 as moot).
Anything else (resolves fine) → this is a new, unprecedented signature for
this codebase and needs fresh diagnosis, not a guess. No merchant code
change shipped this pass — flipping `client_type` again would not address
a DNS resolution failure, and deprecating without the dig confirmation is
exactly the "respond to evidence nobody re-verified" mistake this task's
brief warns against (the megatech-ke revert, 2026-08-21).

**The backlog is now the dominant finding, not any single merchant.** 28
PRs (#107–#139) span 2026-10-31 to 2026-12-19, every one evidence-backed,
none merged since #105 landed on 2026-10-29 — 53 days and counting. Six of
this pass's seven corroborated legs already have a correct fix or
diagnostic sitting on an open branch; the eighth (jojabo-ke) needs one
dig command this environment cannot run. Opening a 29th PR to restate any
of this would just add to the pile — **recommend an operator work through
the open-PR queue** (starting with the diagnostic-only PRs #107/#109/#112/
#113/#114/#127, which have no behavior change and are safe to merge
immediately) before the next scheduled pass, or this cycle repeats
indefinitely.

`python3 -m pytest -q` — all tests pass (exit 0). `python3 -m ruff check
scrapers/ tests/` — clean. No code changed this pass; this is a docs-only
write-up.

**Cross-check against the deprecation list.** No already-deprecated
merchant (7 Shopify, techonline-ke, zuka-ke, finetech-ke, overtech-ke,
nairobitvshop-ke, tclke-ke, smartdevices-ke, eamobitech-ke, audiocom-ke,
hisense-kenya-ke, sollatek-ke's stray row) produced any signal in this
window.

**Verification.** Docs-only change — no scraper or workflow code touched.
`python3.13 -m pytest -q` (644 tests, all pass) and `python3.13 -m ruff
check scrapers/ tests/` (clean), both run against unmodified `main` before
this write-up.
window. `wc-nairobilaptops-ke` failed once (one of the 4 runs checked) and
passed the other 3 — a blip, not acted on, per the megatech-ke lesson
(§8j).

**Verification.** `python3.13 -m pytest -q` (all tests pass) and `python3.13
-m ruff check scrapers/ tests/` (clean), both run after the pixels-ke
removal in this same change.

## 8ay. Backlog landed, and three of the eight stale legs diagnosed from a networked host (2026-12-26)

Two things made this pass different from §8ah-§8ax. First, the 31-PR
backlog those sections kept reporting was merged. Second, this one ran
somewhere with ordinary internet access, so the merchant sites could be
fetched directly instead of inferred from matrix colour — which is what
finally settled armco-ke, open since §8u.

**The backlog is gone.** 30 of the 31 open PRs (#107-#141) merged. The
one held back was #118 (techstore-ke to playwright-stealth): the 403 it
targets has not recurred, techstore has been green 6/6 recent runs, and
its Store API answers with 517 products on the current cffi client, so
the escalation was closed as stale rather than landed. Four conflicts
needed a judgement call, all of them two PRs setting the same constant:
the widest value won (`body_head` 2000, `first_card_head` 4000) since
every one of those PRs was arguing for "wider than before". Landing 18
triage sections that all insert at the same anchor also interleaved
them; they were reordered to §8ah-§8ax in a follow-up commit.

**armco-ke: fixed, and it was never a bot block.** The storefront was
rebuilt on a Svelte frontend, so there is no WooCommerce DOM left for
the HTML scraper to find — that is the `theme-christmas` shell §8u-§8ax
kept capturing and could not classify. WordPress and WooCommerce are
still the backend: `/wp-json/wc/store/v1/products` returns the whole
catalog (`X-WP-Total: 479`). Moved to `scrapers/merchants/armco.py` on
the shared WC Store API path. Dry run yields **396 listings against 29
on record**, across 11 leaves. The 83 products that route nowhere are
clusters this taxonomy has no leaf for (space heaters, fans and air
conditioning, vacuum cleaners, DVD players, TV wall brackets, assorted
small cooking appliances); they drop, per the helper's normal behaviour,
and that was a deliberate call rather than an oversight.

**fivestar-ke: deprecated.** Every path on fivestar.co.ke 302s to
`/cgi-sys/suspendedpage.cgi`, a real 200 whose body is cPanel's
"Account Suspended" placeholder — the same shape as pixels-ke (§8ak).
Confirmed 6/6 consecutive runs and confirmed directly off a residential
IP, so it is not IP reputation and no `client_type` applies. 252
listings; catalog covered by Jumia, Kilimall, Phone Place, Avechi,
Hotpoint and Dixons.

**solarshop-ke: moved to the Store API, pending confirmation.** Every
leaf had been returning Cloudflare's `522: Connection timed out` on
every run, while the same pages serve fine from a residential IP. A 522
is Cloudflare failing to reach the origin, not a client block, and the
category pages are ~1MB of HTML each — the working theory is that the
origin times out building them cold while the edge serves everyone else
a warm copy. The Store API returns the same catalog as compact JSON and
yields **808 listings against 41 on record**. This is the one change
this pass that a scheduled run still has to confirm: it cannot be tested
from a GHA IP here. If 522s persist, the next step is the origin, not
another `client_type` — solarshop was already on `playwright-stealth`,
the strongest client available, and it did not help.

**xiaomi-ke: the obvious escalation is ruled out, so it was not made.**
Every path including the homepage returns Cloudflare's `Attention
Required!` block, and it is not GHA-specific — a residential IP gets the
same 403. Driving it with real headless Chromium and a Chrome UA also
returns 403, so this is a hard WAF deny rather than a TLS fingerprint or
a JS challenge, and `playwright-stealth` would not clear it. Deliberately
shipped no `client_type` change: that escalation is the one every
previous pass would have reached for, and it is now known not to work.
#129's diagnostics merged this pass, so the next scheduled run will print
the real status instead of failing silently; deprecation is the likely
call but the 110 listings deserve that confirmation first.

**jojabo-ke: §8ax's open question is answered.** That section could not
run the mandated `dig` check and left deprecation hanging on it.
`jojabotechnologies.co.ke` resolves fine at 8.8.8.8 (Cloudflare IPs), and
the current runs are back to `HTTPError`, not the `DNSError` §8ax saw —
so the DNS episode was transient and #108's escalation applies as
written. Not a dead domain; no deprecation.

**One shared fix.** The WC Store API helper never unescaped HTML
entities in product names, so titles reached the matcher as literal
`4.5&#8243;` / `&#038;` text and poisoned the canonical key. armco-ke
is 417/479 titles affected, which is why it surfaced now; merchants
already on this path are barely touched (techstore 0/100, patabay
3/100), so correcting it does not churn existing product matches.

**Verification.** `ruff check .` clean and `pytest -q` at 650 passed
(two new coverage regression tests), with one pre-existing local-only
failure in `test_sitemap_cache.py` that needs CI's seeded DB. Both new
scrapers were dry-run end-to-end against the live sites: unique URLs,
no implausible prices, no missing titles or images.

## 8az. Scheduled triage — the §8ay escalations' first live run, and it didn't hold (2026-12-27)

No `DATABASE_URL`, no general web egress this pass (confirmed directly: a
`curl` to `www.quickmart.co.ke` and `jojabotechnologies.co.ke` both came
back `connect_rejected` from the agent proxy) — the normal constraints,
not §8ay's networked exception. Signal is `gh run list --workflow=scrape.yml`
plus `gh api .../actions/jobs/<id>/logs`, covering the four scheduled runs
`51735647007` → `51983934592` (2026-12-25 06:57 → 2026-12-26 17:39 UTC),
the first of which predates §8ay's backlog merge and the last of which is
the first *scheduled* run after it.

**The backlog landing held, confirmed live rather than just merged.**
`armco-ke` and `solarshop-ke`'s new Store API legs are green in
`51983934592` (not merely `mergeable: true` — actually run and passed), and
`wc-fivestar-ke` / `wc-pixels-ke` dropped out of the matrix cleanly with no
orphaned job. Zero open PRs (`gh api repos/WambuaSimon/pricekenya/pulls`
returns an empty list) — the first time in this triage's history that
there has been no backlog to report.

**`all-quickmart` and `wc-jojabo-ke`: the escalation §8ay shipped failed on
its first live attempt.** Both were already carrying a `playwright-stealth`
`client_type` going into this pass (quickmart's 2026-11-06 comment in
`scrapers/merchants/quickmart.py`; jojabo's in
`scrapers/config/wc_merchants.py:78`, attributed to "#108's escalation").
Run `51983934592`, the first scheduled run to actually exercise that code:

```
RuntimeError: Cloudflare challenge unresolved on https://www.quickmart.co.ke/4301 (status=403, title='Just a moment...')
  at scrapers/common/base.py:166, tenacity.RetryError wrapping it (job 160726903519)

[wc] jojabo-ke/audio page1 GET failed: RuntimeError: Cloudflare challenge unresolved on https://jojabotechnologies.co.ke/product-category/audio-mixer/ (status=403, title='Just a moment...')
  (job 160726905146, same signature on every leaf)
```

This is a different failure than the three older runs in this window show
for the same two legs — `curl_cffi.requests.exceptions.HTTPError: HTTP Error
403` for quickmart, bare `RetryError[HTTPError]` for jojabo — because those
three runs predate the merge and were still exercising the old `cffi`
client. The new signature is the stealth *browser* reporting, explicitly,
that it saw the `Just a moment...` interactive challenge and could not clear
it. Per `.claude/skills/scraper-triage/references/signatures.md`'s escalation
ladder, "nothing above `playwright-stealth`... a merchant still blocked on
`playwright-stealth` is a deprecation conversation, not an escalation one."

**Not acted on.** That reads like the opening of a deprecation case for
both, but it is exactly one data point for a signature that did not exist
in this window until the merge that introduced it, and this pass has no way
to reach either site directly to rule out a one-off Playwright timeout
(same no-egress constraint as every pass except §8ay's). Treating one
unverified run as proof is the §8j/megatech-ke mistake restated. Flagging
for re-confirmation over the next 1-2 scheduled passes — two or more
consecutive runs showing the identical `Just a moment...`-unresolved
signature would clear the bar this skill sets for a deprecation proposal;
one does not.

**`all-mybigorder` and `wc-nextbuy-ke`: already on `cffi`, now failing one
rung up from where they were.** Both merchants' established fix for their
original TLS-fingerprint block was Chrome TLS impersonation
(`CffiPoliteClient` in `scrapers/merchants/mybigorder.py`; `client_type:
"cffi"` in `wc_merchants.py:371` for nextbuy-ke) — and both are still
configured that way. But the signature in run `51983934592` has moved from
httpx's `RetryError[HTTPStatusError]` (what both merchants showed when
§8aw last looked) to a bare `HTTPError` — `RetryError[<Future ...
raised HTTPError>]` for mybigorder, three repeated `HTTPError: HTTP Error
403:` prints for nextbuy. That is the same "`cffi` rejected → maybe
`playwright-stealth` (test first)" row that quickmart and jojabo just
climbed — and just failed on, live, in this same run. No escalation PR
opened for either: shipping the identical untested escalation right after
watching it fail for two sibling merchants isn't a good use of review time,
and this session cannot run the skill's mandated Playwright test against
either site to check first.

**`all-xiaomi`: unchanged from §8ay, and the diagnostic gap §8ay implied
would close did not.** §8ay said PR #129's widened diagnostic "will print
the real status instead of failing silently" on the next run. It didn't —
`51983934592`'s xiaomi-ke job still logs only `[xiaomi-ke] page1 GET
failed: RetryError: RetryError[<Future ... raised HTTPError>]`, no status
code, no body head. Reading `scrapers/merchants/xiaomi.py:152-163`, the
widened `body_head` print only fires when `client.get()` *returns* a
response with `status_code >= 400`; when the client raises instead of
returning (which is what a `curl_cffi` `HTTPError` does), the `except`
branch only prints `type(exc).__name__: {exc}`, never the exception's own
`.response`. That's a real gap, but not a new question: §8ay already
confirmed, from a residential IP and from real headless Chromium with a
Chrome UA, that xiaomi returns `Attention Required! | Cloudflare` — the
hard-WAF-deny signature, not the clearable `Just a moment...` one — so the
missing in-CI confirmation doesn't change the conclusion. Not fixed this
pass: it's an observability nice-to-have for a merchant §8ay already
closed the escalation question on, and this task's deprecation bar (dead
domain or network-layer drop) is narrower than "confirmed hard WAF deny,"
so xiaomi-ke is left exactly where §8ay left it rather than deprecated here.

**Two new/renewed health-only signals, neither actionable yet.**
`naivas-ke` stays in the state §8ar-§8aw already described — matrix leg
green, only the DB-backed `health` table shows it stale (971.6h in this
pass's run) — unchanged, not re-investigated. `devicestech-ke` is new to
this log: 132.2h stale with only 3 listings on record (all 3 in stock),
last successfully checked 2026-12-21 06:35 UTC and nothing since. 3 is
below `MIN_PRIOR_LISTINGS_FOR_CHECK` (5), so the zero-yield guard can't
fire even if every leaf now yields nothing, and `wc-devicestech-ke` has
stayed green in all 4 runs this pass regardless. No error signature exists
to diagnose because nothing is failing loudly — this is the floor's blind
spot working as designed on a merchant small enough to hide in it. Worth a
look once it crosses the floor or the stale hours climb enough to rule out
a transient gap, but not yet actionable.

**Noise, not pattern:** `phonesstore-ke` failed only in the oldest run
checked (`51735647007`) and was green in the three after — one-run blip,
per the skill's own "known-noisy legs" list. `wc-smartphoneskenya-ke`
failed in the two oldest runs (`51735647007`, `51830957986`) and recovered
in the two most recent — two consecutive is normally the bar for "pattern,"
but it's green in both runs since, so this reads as resolved rather than
ongoing.

**No PR opened this pass — fix or deprecation.** Every persistently-broken
leg either (a) just had its only remaining escalation fail live and needs
re-confirmation, not a reaction, (b) would need the identical untested
escalation that (a) just watched fail, or (c) is already fully diagnosed
with no further client-side fix and doesn't meet this task's deprecation
bar. No scraper code changed, so no pytest/ruff run was needed against
`main`; nothing in this repo was touched beyond this section.

## 8ba. Scheduled triage — quickmart/jojabo clear the re-confirmation bar §8az set; deprecation call left for a human (2026-12-29)

Same no-egress constraint as every pass except §8ay (confirmed directly: `curl`
to all four sites below, through the agent proxy, came back `connect_rejected,
HTTP 403` for the host). Signal is `gh run list --workflow=scrape.yml` plus
`gh api .../actions/jobs/<id>/logs`, covering the four scheduled runs after
§8az's window: `52064202731` → `52398713347` (2026-12-27 05:41 → 2026-12-28
22:25 UTC).

**Same five legs, every run, no new merchant.** `scrape (all-quickmart)`,
`scrape (all-xiaomi)`, `scrape (all-mybigorder)`, `scrape (wc-jojabo-ke)`,
`scrape (wc-nextbuy-ke)` failed in all four runs. `health` also failed in all
four, but that is the job doing its job: it exits non-zero whenever
`BROKEN: N active merchant(s) stale > 30h` is non-zero, and the seven names it
lists in `52398713347` are the same seven §8az already carries —
`nextbuy-ke` (2032.8h), `mybigorder-ke` (1360.6h), `quickmart-ke` (1274.8h),
`naivas-ke` (1024.4h), `xiaomi-ke` (927.6h), `devicestech-ke` (185.0h, up from
132.2h in §8az — still 3 listings, still below `MIN_PRIOR_LISTINGS_FOR_CHECK`
(5), still no error signature to diagnose), `jojabo-ke` (136.7h). Nothing
crossed a new threshold worth acting on.

**Noise:** `scrape (wc-quest-ke)` was `cancelled` in the two oldest runs here
and `success` in the two most recent, including `52398713347` — a blip, not a
pattern, consistent with the skill's own noisy-leg list.

**`quickmart-ke` and `wc-jojabo-ke`: §8az's "one data point" is now five.**
§8az set the bar at "two or more consecutive runs showing the identical
`Just a moment...`-unresolved signature" before treating the `playwright-stealth`
failure as more than a one-off. All four runs checked this pass show the exact
same signature, e.g. from job `162081786724` (run `52398713347`):

```
RuntimeError: Cloudflare challenge unresolved on https://www.quickmart.co.ke/4301 (status=403, title='Just a moment...')
```

and from job `162081789418` (same run), on every one of jojabo's ~20 leaf
category pages:

```
[wc] jojabo-ke/audio page1 GET failed: RuntimeError: Cloudflare challenge unresolved on https://jojabotechnologies.co.ke/product-category/audio-mixer/ (status=403, title='Just a moment...')
```

That is five consecutive runs total (the one §8az analysed plus these four)
on the strongest client this codebase has, all showing the interactive
challenge standing unresolved. Per
`.claude/skills/scraper-triage/references/signatures.md`'s escalation ladder,
there is nothing above `playwright-stealth` to try — this is the deprecation
conversation, not an escalation one. **Not acted on here.** Two things hold
it back from a PR: first, CLAUDE.md is explicit that a merchant is never
deprecated without asking, and no one is watching this scheduled run to ask.
Second, this task's own deprecation bar is narrower than the skill's — "dead
domain or network-layer block," and a `403` with a served challenge page is
neither; it is an application-layer WAF/bot-mitigation deny, the same
category §8ay left `xiaomi-ke` in deliberately. So this is flagged as a
decision point for a person, not written up as a deprecation PR: quickmart-ke
(553 listings on record) and jojabo-ke (82) have now exhausted every
client-side option this repo has, the same place xiaomi-ke (110) has sat
since §8ay.

**`all-mybigorder` and `wc-nextbuy-ke`: unchanged from §8az.** Still the bare
`HTTPError` signature on `cffi` (`RetryError[<Future ... raised HTTPError>]`
for mybigorder; three repeated `HTTPError: HTTP Error 403:` prints for
nextbuy, job `162081793698`), still one rung below where quickmart/jojabo just
got stuck, still untested — this session has no way to dry-run
`playwright-stealth` against either site before shipping it, and shipping the
identical untested escalation that just failed live for two sibling merchants
is still not a good use of review time. No change made.

**`all-xiaomi`: unchanged from §8az.** `162081788826` prints the same bare
`RetryError: RetryError[<Future ... raised HTTPError>]`, no status, no body
head — the observability gap §8az found in `scrapers/merchants/xiaomi.py:152-163`
(the widened `body_head` print only fires when `client.get()` returns a
≥400 response rather than raising) is still there and still doesn't change
the conclusion §8ay already reached from a residential IP and real headless
Chromium: hard WAF deny, not a clearable challenge.

**No PR opened, nothing deprecated.** Zero open PRs before and after this
pass (`gh api repos/WambuaSimon/pricekenya/pulls` empty both times) — the
backlog stayed cleared. The one actionable item this pass surfaces is a
decision, not a diff: whether quickmart-ke and jojabo-ke now belong with
xiaomi-ke as merchants fully blocked with no client-side fix available, which
is a call for whoever reviews this log, not for an unattended run to make.
No scraper code changed, so no pytest/ruff run was needed against `main`.

## 8bb. Scheduled triage — same five legs for a third pass, no new ground to cover (2026-12-31)

Same no-egress constraint as every pass except §8ay (confirmed directly: `curl`
to `www.quickmart.co.ke` and `jojabotechnologies.co.ke`, through the agent
proxy, came back `connect_rejected, HTTP 403` for the host). Signal is
`gh run list --workflow=scrape.yml` plus `gh api .../actions/jobs/<id>/logs`,
covering the four scheduled runs after §8ba's window: `52469332821` →
`52823712628` (2026-12-29 07:02 → 2026-12-30 19:29 UTC).

**Same five legs, every run, identical signatures to §8ba — re-confirmed,
not re-filed.** `scrape (all-quickmart)`, `scrape (all-xiaomi)`,
`scrape (all-mybigorder)`, `scrape (wc-jojabo-ke)`, `scrape (wc-nextbuy-ke)`
failed in all four runs. Pulled the actual log line from the most recent
(`52823712628`, 2026-12-30 19:29) rather than trusting matrix colour:

| Leg | Signature (job ids in run `52823712628`) | Unchanged from |
|---|---|---|
| `all-quickmart` | `RuntimeError: Cloudflare challenge unresolved on https://www.quickmart.co.ke/4301 (status=403, title='Just a moment...')` (job `163516238522`) | §8ba |
| `wc-jojabo-ke` | Same `Cloudflare challenge unresolved ... status=403, title='Just a moment...'` on every leaf (job `163516240735`) | §8ba |
| `all-mybigorder` | `RetryError[<Future ... raised HTTPError>]` on every category (job `163516240503`) | §8ba |
| `wc-nextbuy-ke` | `HTTPError: HTTP Error 403` + `ScraperYieldTooLow` on `phones` (job `163516245742`) | §8ba |
| `all-xiaomi` | Bare `RetryError: RetryError[<Future ... raised HTTPError>]`, no status, no body head (job `163516240530`) | §8ba (same observability gap §8az found, still unfixed, still not decision-relevant) |

**`quickmart-ke` and `jojabo-ke`: the decision point §8ba flagged is now
nine consecutive runs deep, still unaddressed.** §8az set the bar at two
consecutive `playwright-stealth`-unresolved runs before treating it as more
than a blip; §8ba confirmed five; this pass's four runs make nine straight,
all identical. There is nothing above `playwright-stealth` in this repo's
escalation ladder. Not opening a PR — there is no further client-side change
to propose, and CLAUDE.md is explicit that a merchant is never deprecated
without asking a human, which an unattended scheduled run cannot do. This is
the same call §8ba already surfaced; repeating the PR-less flag a third time
without a response is itself a signal, noted in this pass's report.

**`all-mybigorder` and `wc-nextbuy-ke`: still one rung below, still
untested.** Unchanged from §8ba — both are on `cffi`, both show the
`HTTPError` rung that preceded quickmart/jojabo's own climb to
`playwright-stealth`, and shipping that identical untested escalation right
after watching it fail live for two sibling merchants nine runs running is
still not a good use of review time. This session has no way to dry-run
Playwright against either site to check first.

**`all-xiaomi`: unchanged from §8ay/§8az/§8ba.** Hard WAF deny
(`Attention Required! | Cloudflare`, confirmed from a residential IP and
real headless Chromium in §8ay) — already fully diagnosed, no client-side
fix available, doesn't meet this task's deprecation bar (dead domain or
network-layer block only). Left exactly where it was.

**`naivas-ke`: unchanged.** Still DB-stale (1069.5h in this pass's
`health` run) with a green matrix leg — the same gap §8ar-§8ba already
described, not re-investigated.

**`devicestech-ke`: resolved, not acted on.** §8az/§8ba flagged it
climbing (132.2h → 185.0h) while below `MIN_PRIOR_LISTINGS_FOR_CHECK` (5).
This pass's `health` output shows it at `0.3h` — it was successfully
scraped again at 2026-12-30 20:24 UTC, confirming the earlier climb was a
gap rather than a persistent break. No longer on the `BROKEN` list.

**New, same blind spot: `camerastore-ke`.** First appearance in this log.
`health` shows it `active`, 2 listings, `45.3h STALE`, matrix leg green in
all four runs checked. 2 is below the zero-yield floor (5), so a silent
zero-yield wouldn't trip the guard — the identical shape `devicestech-ke`
just resolved from. No error signature exists to diagnose because nothing
is failing loudly. Not actionable yet, per the same reasoning §8az applied
to devicestech-ke: worth a look only once it crosses the floor or the stale
hours climb enough to rule out a transient gap.

**Noise, not pattern:** `wc-quest-ke`, `phonesstore-ke`,
`wc-smartphoneskenya-ke` and `wc-nairobilaptops-ke` were green in all four
runs checked this pass — no recurrence of the blips §8ba/§8az noted on any
of them.

**No PR opened, nothing deprecated.** Zero open PRs before and after this
pass (`gh api repos/WambuaSimon/pricekenya/pulls` empty both times). Every
persistently-broken leg is in the same state §8ba already described: two
(quickmart-ke, jojabo-ke) have exhausted every client-side escalation and
are waiting on a human deprecation call; two (mybigorder-ke, nextbuy-ke)
would need that same exhausted escalation, untested, right after watching
it fail for their siblings; one (xiaomi-ke) is a confirmed hard WAF deny
already left where §8ay put it. No scraper or workflow code changed, so no
pytest/ruff run was needed against `main`.

## 8bc. Scheduled triage — phonesstore-ke breaks its noisy pattern, the quickmart/jojabo decision point reaches a fourth pass unanswered (2027-01-01)

No `DATABASE_URL`, no general web egress this pass (confirmed directly:
`curl` to `phonesstorekenya.com` came back `connect_rejected, HTTP 403`
from the agent proxy, the same as every pass except §8ay). Signal is
`gh run list --workflow=scrape.yml` plus `gh api .../actions/jobs/<id>/logs`,
covering the four scheduled runs after §8bb's window: `52693769540` →
`53028112692` (2026-12-30 06:20 → 2026-12-31 19:48 UTC).

**Same five legs, every run, identical signatures — re-confirmed, not
re-filed.** `scrape (all-quickmart)`, `scrape (all-xiaomi)`,
`scrape (all-mybigorder)`, `scrape (wc-jojabo-ke)`, `scrape (wc-nextbuy-ke)`
failed in all four runs with the exact signatures §8ba/§8bb already logged
(`Cloudflare challenge unresolved ... title='Just a moment...'` for
quickmart/jojabo; bare `RetryError[<Future ... raised HTTPError>]` for
mybigorder/xiaomi; `HTTPError: HTTP Error 403` + `ScraperYieldTooLow` for
nextbuy). Not re-quoted in full here — see §8bb's table, still accurate
line for line.

**`quickmart-ke` / `wc-jojabo-ke`: the deprecation decision §8ba first
flagged (2026-12-29) is now a fourth consecutive pass with no response.**
§8az set the bar at two consecutive `playwright-stealth`-unresolved runs;
that bar was cleared in §8ba. This pass's four runs make thirteen straight
identical runs on the strongest client this repo has. Still not opening a
PR — CLAUDE.md requires asking a human before deprecating a merchant, and
no one has answered the flag §8ba/§8bb/this pass keep raising. Noting
explicitly: a decision point re-surfaced unchanged for four scheduled
passes running is itself worth a human's attention, separate from the
underlying scraper question.

**New: `phonesstore-ke` fails twice in a row, breaking the noisy pattern
the skill documents for it.** `signatures.md` lists `phonesstore-ke` as
"known-noisy" — roughly one run in six, recovers unaided, and "two
consecutive is [a pattern]." It was green in all four runs §8bb checked
(`52693769540` success, `52823712628` success) and then failed in both
runs since (`52914586233`, job `163820140321`; `53028112692`, job
`164197777326`), identical signature both times:

```
ScraperYieldTooLow: phonesstore-ke: yielded ZERO listings but had 962 on record.
[wc-store] phonesstore-ke page1 GET failed: RetryError: RetryError[<Future ... state=finished raised HTTPError>]
```

That is the `RetryError[HTTPError]` under `cffi` row — "maybe
`playwright-stealth`, test first." No status code or body head in either
log (the same `client.get()`-raises-instead-of-returns observability gap
§8az found in `xiaomi.py`, present here too since `phones_store.py` uses
the same `fetch_wc_store_catalog` default `client_type="cffi"`). This
session has no egress to `phonesstorekenya.com` to dry-run
`playwright-stealth` first, and the skill is explicit the test isn't
optional. Two consecutive runs clears this repo's usual pattern bar, but
given `phonesstore-ke`'s documented noise rate, flagging for
re-confirmation next pass rather than shipping an untested escalation off
two data points — the same caution §8az applied to quickmart/jojabo
before treating their first failure as real.

**New, same blind spot, climbing further: `camerastore-ke`.** §8bb logged
it at 45.3h stale, 2 listings, green matrix leg. This pass's `health`
output (run `53028112692`) shows `69.6h STALE`, still 2 listings, still
`active`, matrix leg still green in all four runs checked. Still below
`MIN_PRIOR_LISTINGS_FOR_CHECK` (5), so the zero-yield guard still can't
fire — unchanged reasoning from §8bb, not actionable yet.

**`devicestech-ke`: stayed resolved.** §8bb reported it back to `0.3h`
after §8az/§8ba's climb. This pass's `health` output no longer lists it at
all among the 7 `BROKEN` merchants — confirmed still healthy, not
re-investigated further.

**`naivas-ke`: unchanged.** Still DB-stale (`health` shows it in the
`BROKEN` list every run this pass) with a green matrix leg — the same gap
§8ar onward already described.

**Noise, not pattern:** no leg other than `phonesstore-ke` showed a new or
renewed blip in the four runs checked. The `notify` job failed in the
newest run (`53028112692`) with `curl: (35) Recv failure: Connection reset
by peer` posting to the Telegram API — a transient runner-side network
error unrelated to any merchant scraper, not investigated further; it is
not a `scrape (*)` leg and outside this task's scope.

**No PR opened, nothing deprecated.** Zero open PRs before and after this
pass. Every persistently-broken leg is in the same state §8bb already
described, plus phonesstore-ke now flagged for re-confirmation next pass.
No scraper or workflow code changed, so no pytest/ruff run was needed
against `main`.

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
