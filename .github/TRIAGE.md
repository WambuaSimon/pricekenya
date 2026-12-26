# The TRIAGE block

**Trigger:** add the `autofix` label to a PR. (Or run the *Approve
scraper fix* workflow manually with a PR number.)

`approve-fix.yml` sends you a brief on Telegram and then waits on the
`scraper-fixes` environment for your approval. The brief is only worth
anything if it answers *"should I say yes?"* without opening a laptop.

So any PR that goes through the gate should carry a TRIAGE block in its
body. It is an HTML comment, so it is invisible when reading the PR on
GitHub, and the workflow extracts it verbatim.

```
<!-- TRIAGE
merchant:  armco-ke
signature: HTTP 200, zero cards, no woocommerce markup (since 2026-09-29)
cause:     storefront rebuilt on Svelte; WooCommerce still backing it
change:    move to the WC Store API path
evidence:  dry-run yielded 396 listings (29 on record)
verified:  YES - ran end-to-end against the live site
blast:     1 merchant, reversible, no taxonomy change
-->
```

Without a block the workflow falls back to the first few lines of the PR
body, which is usually prose and usually unhelpful. Not fatal, just worse.

## The fields, and why each one earns its place

**`merchant`** — which leg. One PR per merchant; update the existing PR
rather than opening a second one. A pile of PRs is what made this gate
necessary in the first place (31 of them, 53 days, #107-#141).

**`signature`** — the log line, not an interpretation. Include when it
started. This is what a later pass compares against to decide whether the
PR is still relevant; #118 stayed open seven weeks after its 403 stopped
happening because nothing re-checked.

**`cause`** — the actual mechanism. "Bot posture change" is not a cause.
"Rebuilt on Svelte, WooCommerce still backing it" is.

**`evidence`** — numbers from an actual run. Listing counts before and
after are the strongest form.

**`verified`** — the most important field. `YES` means the fix was
executed and produced listings. `NO` means it is reasoning, however good.
armco-ke (`YES`, 396 listings) and solarshop-ke (`NO`, could not test a
Cloudflare 522 from a GitHub IP) shipped in the same PR and deserved
different levels of scrutiny. A gate that cannot tell them apart will
eventually wave through a confident guess.

**`blast`** — what breaks if this is wrong, and whether it reverses.

## What the gate will not do

It refuses to merge any PR that touches `approve-fix.yml` itself or
`.claude/settings*.json`. An approval gate that can be used to edit the
approval gate is not a gate. Those get merged by hand, on purpose.

## Classes of change

Not everything needs the same scrutiny, and the brief should make the
class obvious:

| Class | Examples | Treatment |
|---|---|---|
| Observability only | widening a diagnostic snippet, adding a log line | Safe. No behaviour change — #107/#109/#111/#112/#113 were all this. |
| Behavioural, reversible | `client_type` flip, scraper-path migration, URL/selector fix | The normal case for this gate. |
| Destructive or global | deprecating a merchant, editing the category taxonomy | Always read the PR. Deprecation removes a revenue source (fivestar-ke was 252 listings); a taxonomy change hits the whole site, not one leg. |
