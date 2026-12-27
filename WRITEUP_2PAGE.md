# RTE 25% Admission Pack Verifier

**Track 1: Paperwork on autopilot.** Built in BharatGen Playground Studio with Patram 1.5. No code.

## The problem

India's Right to Education Act reserves 25% of entry seats in private schools for children from low-income and disadvantaged families. Each family submits a pack: an application form, proof of birth, an income certificate, proof of residence, a category certificate and a declaration. A clerk must check that every paper is present, still valid, and agrees with the others. A small mismatch can cost a child a seat, and a missed one lets in a pack that should have been stopped.

The user is that clerk. The workflow sorts each pack into one of three queues and shows the reason. A person confirms every decision.

## How it works

Patram reads. Fixed rules decide. A person confirms.

1. The 7-page pack is uploaded in three parts: pages 1-2, 3-4 and 5-7.
2. Three Extract steps read 43 fields, including whether a page looks legible, signed, sealed, stamped over or handwritten.
3. One Check step runs 30 checks: 18 hard ones that can fail a pack, such as a missing paper, age, income limit or a name that disagrees, and 12 that flag it for review. Four more entries pick the queue.
4. The pack goes to PASS, FAIL or NEEDS REVIEW. Each run costs 15 credits.

We never ask the model whether a child is eligible.

**Why three parts?** One Extract refused all 7 pages, because a question can include up to 4. A 4 + 3 split also stopped, with the context full on the 4-page part. The 2 + 2 + 3 split finished on all 24 packs. We did not save logs of the two failed setups, and other splits may work too.

## How we tested it

We made 24 synthetic packs from nine states: 6 clean, 12 with a real defect, and 6 that need a human because of scan quality or a missing signature or seal. Ten are hard cases, such as a sibling's report card used as birth proof. We wrote the expected outcomes before the runs and saved one export per pack. The timestamps are our own, so they cannot prove that order to an outsider.

| Measure | Result |
|---|---|
| Correct queue | 21 of 24 (87.5%) |
| Clean packs wrongly stopped | 0 of 6 |
| Packs with a real defect that were passed | 0 of 12 |
| Packs needing review that were sent to review | 3 of 6 |
| Packs needing review that were passed | 2 of 6 |
| Audited field comparisons matched | 741/746 (99.3%) |

The last row covers 32 of the 43 fields, wherever we had a known answer to compare. This is not an overall test of scan quality.

## What went wrong

All three errors are packs that needed a human. In each one, the model misjudged the quality of the page.

- **TC22, no signature and no seal: passed.** Patram reported both as present.
- **TC24, a quarter of the income certificate cut off: passed.** Every value was read correctly, but the page was reported as legible.
- **TC23, blurred birth certificate: rejected.** Patram read 2026 instead of 2020, so the child looked under age.

One correct result was also partly luck. In TC11 the birth proof was missing. The pack was stopped because the date was blank, not because the rule for a missing paper fired.

## What this means in use

The values Patram read were almost always right. Its opinion about the page was not: it can call a cropped or unsigned certificate fine. Until an independent image check has been validated, a clerk should look at the income certificate in every pack that passes, not only in the ones that look doubtful.

## Limits

- 24 synthetic packs are a small test. Real scans will be messier.
- Neither simpler workflow ran to the end, so we cannot say how much accuracy the rules add over the model alone.
- The income ceilings and dates are the ones printed on our specimen forms. A school must set its own state's values.
- The workflow does not confirm certificates on state portals. That step stays with the clerk.

## Run it yourself

Import `workflow/rte25_studio_v2.json` into the Playground, upload the three parts of any pack from `split_packs_3way/`, and press Run. All 24 packs, the expected outcomes and the raw exports are in the repository, and `python3 tools/audit_live_v3.py` recomputes every number above.

https://github.com/tungbengpx1234-prog/bharatgen-rte25-verifier

*All people and documents are fictional. Prepared with AI coding agents.*
