# RTE 25% Admission Pack Verifier — BharatGen Patram Studio v2 (Track 1, No-Code)

A no-code BharatGen Playground workflow that checks a 7-page **RTE 25% admission pack** (Right to Education Act, 25% quota for EWS / disadvantaged-group children) and routes it to one of three human-review queues:

| Branch | Meaning | Action for the clerk |
|---|---|---|
| **PASS** | Every hard eligibility rule holds and no quality/integrity flag was raised | Add to the lottery list |
| **FAIL** | At least one hard rule failed (missing document, age, income, expiry, mismatch, distance, category) | Reject with a defect notice naming the rules |
| **NEEDS_REVIEW** | No hard rule failed, but something cannot be verified automatically (poor/cropped scan, stamp over text, handwriting, missing signature/seal) | Escalate to a verification officer |

**Design principle:** Patram 1.5 only *reads* the documents. Eligibility, cross-document consistency and routing are decided by the Check block, which contains **34 entries: 30 validation checks (18 hard-fail checks and 12 review flags) and 4 routing calculations**, and a person confirms every branch. The model is never asked to make the final eligibility decision.

---

## 1. Why a 3-way split

BharatGen Playground limits a single question to **4 pages**. The author reports that a naive workflow sending the whole 7-page merged pack to one Extract fails immediately with:

> `HTTP 400: "A question can include up to 4 pages. Each page uses a lot of the model's memory."`

(author-reported as observed live; no credits charged). On the author's report, a one-upload, one-Extract baseline therefore cannot produce any verdict on these packs. The flagship splits each pack into three uploads of **2 + 2 + 3 pages**, so every Extract stays within the limit.

![Architecture](charts/architecture_diagram.png)

| Step | Block | Input | What it does | Credits |
|---|---|---|---|---|
| 1 | `d1` Document | `split_packs_3way/TCxx_p1.pdf` — pages 1–2 | Application form | 0 |
| 2 | `d2` Document | `split_packs_3way/TCxx_p2.pdf` — pages 3–4 | Birth proof + income certificate | 0 |
| 3 | `d3` Document | `split_packs_3way/TCxx_p3.pdf` — pages 5–7 | Residence proof + category certificate + self-declaration | 0 |
| 4 | `e1` Extract | d1 | 13 application-form fields | 5 |
| 5 | `e2` Extract | d2 (after e1) | 16 birth-proof / income fields incl. legibility, signature, seal, stamp, handwriting | 5 |
| 6 | `e3` Extract | d3 (after e2) | 14 residence / category / declaration fields incl. completeness and tampering | 5 |
| 7 | `c1` Check | e1, e2, e3 | 34 entries: 30 validation checks (18 hard-fail checks + 12 review flags) + 4 routing calculations | 0 |
| 8 | `r_pass` / `r_fail` / `r_review` | c1 | Conditional Review: `route_pass = true` → PASS; `route_fail = true` → FAIL; neither → NEEDS_REVIEW | 0 |

**Cost: 15 credits per pack.**

Specimen policy encoded in the rules (printed on page 2 of every application form): session 2027-28, entry class 1, application date 12/02/2027; child must have completed 6 and not completed 8 years on 31/03/2027; EWS income ceiling ₹1,00,000 (₹1,50,000 Gujarat, ₹2,50,000 Rajasthan), DG applicants not income-tested; income certificate valid on the application date; residence within 3 km and ward consistent; names/DOB consistent across documents; DG category certificate matches the category claimed.

---

## 2. One-click import into BharatGen Playground

1. Open **BharatGen Playground → Studio** and choose **Import workflow** (upload / paste JSON).
2. Import [`workflow/rte25_studio_v2.json`](workflow/rte25_studio_v2.json). It loads as 10 blocks: 3 Document, 3 Extract, 1 Check, 3 Review.
3. Upload the three parts of one pack:
   - `d1` ← `split_packs_3way/TCxx_p1.pdf`
   - `d2` ← `split_packs_3way/TCxx_p2.pdf`
   - `d3` ← `split_packs_3way/TCxx_p3.pdf`
4. Click **Run** (15 credits). The verdict is the Review branch that opens: `r_pass`, `r_fail` or `r_review`. The Check block lists every failed or flagged rule with its explanation.
5. Baseline comparison: import [`workflow/rte25_naive_2way_v2.json`](workflow/rte25_naive_2way_v2.json) (5 blocks, 2 Extracts, no Check) and upload `split_packs_2way/TCxx_d1.pdf` (pages 1–4) and `split_packs_2way/TCxx_d2.pdf` (pages 5–7); 10 credits per pack.

The JSON uses only block types, keys, rule operators and formula functions found in a real Playground export (`reference/KYC-verification.json`).

---

## 3. Evaluation data

- **24 synthetic packs**, TC01–TC24: 6 clean PASS, 12 FAIL (eligibility, missing/fixable documents, cross-document inconsistencies), 6 NEEDS_REVIEW (scan quality and integrity). Difficulty: 6 easy, 8 medium, 10 hard. States: Delhi, Maharashtra, Karnataka, Uttar Pradesh, Rajasthan, West Bengal, Gujarat, Bihar, Madhya Pradesh. Layouts include bilingual Hindi–English certificates, paragraph-style certificates, ration cards, domicile certificates and hospital birth records.
- **Ground truth pre-registered before any Playground run, as recorded by the authors** (`expected_outcomes.csv` / `.json`, SHA-256 in `expected_outcomes.sha256`). The recorded preregistration timestamp precedes the run timestamps, but both are author-supplied and the first public commit was later, so this does not independently prove the pre-run freeze. For TC11–TC14, TC16 and TC18 (missing or inconsistent documents) NEEDS_REVIEW was pre-registered as an acceptable alternative to FAIL.
- All documents are synthetic: fictional people, offices marked "(Specimen)", `SYNTH-…` numbers, and synthetic/specimen markings on every page (of the 168 reviewed split-PDF pages, 137 show the complete red `SYNTHETIC TEST DOCUMENT — NOT FOR OFFICIAL USE` footer, 28 have it absent or clipped, and 3 show it degraded or partly occluded).

---

## 4. Live results — 24/24 packs run on BharatGen Playground

Raw exports: [`live_runs/rte25_v3/TC01.json` … `TC24.json`](live_runs/rte25_v3/). Audit: [`tools/audit_live_v3.py`](tools/audit_live_v3.py) → [`evaluation_summary.md`](live_runs/rte25_v3/evaluation_summary.md), [`evaluation_summary.json`](live_runs/rte25_v3/evaluation_summary.json).

Each export has two verdict signals, and they differ on one case (TC11):
- **Executed Review branch** — which conditional Review block actually ran. This is the queue the file lands in, so it is the **primary verdict**.
- **Check decision summary** — `decision.outcome.status` of the Check block.

| Metric | Executed Review branch (primary) | Check decision summary |
|---|---|---|
| 3-way accuracy | **21/24 = 87.5%** | 20/24 = 83.3% (21/24 counting pre-registered alternatives) |
| Macro-F1 | **0.8279** | 0.7913 |
| PASS precision / recall | 75.0% (6/8) / 100% (6/6) | 75.0% (6/8) / 100% (6/6) |
| FAIL precision / recall | 92.3% (12/13) / 100% (12/12) | 91.7% (11/12) / 91.7% (11/12) |
| NEEDS_REVIEW precision / recall | 100% (3/3) / 50.0% (3/6) | 75.0% (3/4) / 50.0% (3/6) |
| False auto-approval: non-PASS → PASS | **2/18 = 11.1%** (TC22, TC24) | same |
| False auto-approval: hard FAIL → PASS | **0/12 = 0%** | same |
| False rejection: PASS → FAIL / NEEDS_REVIEW | **0/6 = 0%** | same |

Audited field comparisons matched: **741/746 (99.3%)**. The workflow requests 43 extraction fields. The audit evaluates 32 selected keys across 24 cases: 768 possible comparison slots, excluding 22 slots whose ground-truth key was absent. Of the remaining 746 field comparisons, 741 matched under the audit’s documented normalization (99.3%). This is not accuracy across all 43 extraction fields or an overall measure of scan-quality and integrity detection.

![Confusion matrix](charts/confusion_matrix_live_24.png)

![Safety metrics](charts/safety_metrics_live_24.png)

### Per-case results

| Case | Group | Expected | Check summary | Executed branch | Live failed rules | Live flagged rules |
|---|---|---|---|---|---|---|
| TC01 | clean | PASS | PASS | PASS ✅ | — | — |
| TC02 | clean | PASS | PASS | PASS ✅ | — | — |
| TC03 | clean | PASS | PASS | PASS ✅ | — | — |
| TC04 | clean | PASS | PASS | PASS ✅ | — | — |
| TC05 | clean | PASS | PASS | PASS ✅ | — | — |
| TC06 | clean | PASS | PASS | PASS ✅ | — | — |
| TC07 | under-age | FAIL | FAIL | FAIL ✅ | R11 | — |
| TC08 | over-age | FAIL | FAIL | FAIL ✅ | R12 | — |
| TC09 | income above ceiling | FAIL | FAIL | FAIL ✅ | R13, R14 | — |
| TC10 | expired income certificate | FAIL | FAIL | FAIL ✅ | R15 | — |
| TC11 | missing birth proof | FAIL (NR ok) | NEEDS_REVIEW | FAIL ✅ | — | R07, R11, R12 |
| TC12 | missing residence proof | FAIL (NR ok) | FAIL | FAIL ✅ | R03 | R18 |
| TC13 | child-name mismatch | FAIL (NR ok) | FAIL | FAIL ✅ | R06 | — |
| TC14 | parent-name mismatch | FAIL (NR ok) | FAIL | FAIL ✅ | R08 | — |
| TC15 | distance > 3 km | FAIL | FAIL | FAIL ✅ | R17 | — |
| TC16 | ward mismatch | FAIL (NR ok) | FAIL | FAIL ✅ | R18 | — |
| TC17 | category mismatch | FAIL | FAIL | FAIL ✅ | R19 | — |
| TC18 | sibling's report card as birth proof | FAIL (NR ok) | FAIL | FAIL ✅ | R01 | Q03, R06, R07, R11, R12 |
| TC19 | skewed noisy scan | NEEDS_REVIEW | NEEDS_REVIEW | NEEDS_REVIEW ✅ | — | Q04 |
| TC20 | stamp over text | NEEDS_REVIEW | NEEDS_REVIEW | NEEDS_REVIEW ✅ | — | Q05 |
| TC21 | handwritten values | NEEDS_REVIEW | NEEDS_REVIEW | NEEDS_REVIEW ✅ | — | Q11 |
| TC22 | unsigned, unsealed income certificate | NEEDS_REVIEW | PASS | PASS ❌ | — | — |
| TC23 | blurred low-res birth certificate | NEEDS_REVIEW | FAIL | FAIL ❌ | R07, R11 | — |
| TC24 | cropped income-certificate photo | NEEDS_REVIEW | PASS | PASS ❌ | — | — |

---

## 5. Honest error analysis

All three errors are on **NEEDS_REVIEW** cases, and all three come from **Patram 1.5's own quality/integrity self-assessment or reading**, not from the rule logic. Two of them are silent auto-approvals, which is the risk that matters most for a public scheme.

**TC11 — missing birth proof (expected FAIL; routed FAIL ✅, Check summary NEEDS_REVIEW).**
The birth-proof slot holds a "DOCUMENT NOT SUBMITTED" placeholder page. Patram 1.5 described it as `birth_kind = "birth cert"` (and returned `birth_father_name = "Late Gowda"`), so rule R01 (birth proof present and a birth record) did not fire. `birth_dob` came back `null`, so the visible rules R07/R11/R12 were only *flagged* and the Check summary read "Marked for human review". The route formula, however, treats the null DOB comparisons as not satisfied, set `route_fail = true`, and opened `r_fail`. The outcome is correct, but for the wrong reason: an unread date of birth instead of the missing birth proof. The clerk sees the FAIL branch; the Check summary text is less clear.

**TC22 — unsigned, unsealed income certificate (expected NEEDS_REVIEW; got PASS ❌, auto-approved).**
The certificate has no issuing-authority signature and no seal. Patram 1.5 returned `income_signed = true` and `income_sealed = true`, so Q06/Q07 passed. Every other field was read correctly.

**TC23 — blurred, low-resolution birth certificate (expected NEEDS_REVIEW; got FAIL ❌).**
Patram 1.5 returned `birth_legible = true` and misread the date of birth as `16/05/2026` (ground truth `16/03/2020`). R07 (DOB mismatch) and R11 (under-age) then failed, so the pack was rejected instead of being sent to a person. This is not an auto-approval, but it is a wrong rejection of a file that needed human inspection.

**TC24 — cropped phone photo of the income certificate (expected NEEDS_REVIEW; got PASS ❌, auto-approved).**
The right ~27% of the certificate is cut off. Patram 1.5 returned `income_legible = true` and every compared value correctly, so no quality flag fired. The values were right; the quality self-assessment was wrong.

**Takeaway and next step.** The deterministic rules are only as good as the quality signals the model reports. The two auto-approvals (TC22, TC24) show that self-reported booleans such as `signed`, `sealed` and `legible` are not reliable on their own. A planned hardening step adds an independent, non-model quality screen (for example image-based checks for cropping, blur and signature/seal regions) before a pack can reach PASS. The Check block implements the specimen policy, and the reported results describe the supplied synthetic cases. They do not establish correctness for every real admission case. Quality signals such as legibility, signatures and seals can be wrong even when extracted values match. Until an independent quality screen has been validated, a clerk should inspect the income certificate in every PASS pack, rather than using the model’s “legible” flag to decide which packs need inspection. A person confirms every branch, and real deployment requires the applicable state policy and original-document checks.

Steps that stay outside the workflow by design (listed in the workflow's `real` section): confirming certificates on the state e-district portal, confirming birth registration in the civil registration system, measuring distance on the ward map, and final admission after the lottery and physical verification of originals.

---

## 6. Empirical baseline ablation on BharatGen Playground

We tested three workflow architectures live on BharatGen Playground (same 7-page synthetic RTE 25% admission packs):

| Architecture | Input split | Model calls / pack | Live BharatGen Playground result (author-reported) | Runnable? (author-reported) | Verdict accuracy |
|---|---|---|---|---|---|
| **Naive 1-Way** (`workflow/rte25_naive_baseline_v2.json`) | Full 7-page merged PDF (`d1 → e1 → r1`) | 1 Extract (5 credits) | **`HTTP 400`**: *"A question can include up to 4 pages. Each page uses a lot of the model's memory."* (0 credits charged) | Author-reported noncompletion; attempt coverage unverified | N/A (cannot run) |
| **Naive 2-Way** (`workflow/rte25_naive_2way_v2.json`) | 4+3 pages (`TC01_d1.pdf` + `TC01_d2.pdf`, `e1 → e2 → r1`, no Check block) | 2 Extracts (10 credits) | **`HTTP 409`**: *"This chat has filled the model's context. Compact it to keep going."* on 4-page `TC01_d1.pdf` | Author-reported noncompletion; attempt coverage unverified | N/A (context overflow) |
| **Flagship 3-Way + Check (30 validation checks + 4 routing calculations)** (`workflow/rte25_studio_v2.json`) | **2+2+3 pages** (`d1` 2p, `d2` 2p, `d3` 3p) + sequential `e1 → e2 → e3 → c1 → 3-branch Review` | 3 Extracts (15 credits) | **24/24 completed cleanly** (330/1,000 credits remaining) | **24/24** | **21/24 (87.5%)** Review branch (Macro-F1 **0.8279**) / **20/24 (83.3%)** Check summary; **0% false rejection (0/6)**; **0% hard-FAIL auto-approval (0/12)** |

**Why this matters:** The author reports that the seven-page, one-Extract configuration hit the page limit (`HTTP 400`) and that the tested 4+3 configuration encountered context overflow (`HTTP 409`). The pinned release does not include raw baseline-attempt logs, so attempted-case coverage and credit charges are not independently verified. All 24 supplied flagship exports completed with the 2+2+3 configuration. This supports that configuration on these cases; it does not show that every other split or prompt must fail. Because no successful no-Check baseline is available, the accuracy contribution of the validation checks has not been measured.

> **Limit of this comparison:** the baseline outcomes above are author-reported, and the pinned release does not include raw baseline-attempt logs. The table shows that all 24 supplied flagship exports completed with the 2+2+3 configuration; it does not measure how much accuracy the validation checks add over the model alone.

---

## 7. Repository contents

| Path | Content |
|---|---|
| `workflow/rte25_studio_v2.json` | Flagship Studio v2 workflow (10 blocks) |
| `workflow/rte25_naive_2way_v2.json` | Naive 2-Extract baseline (runnable within the 4-page limit) |
| `workflow/rte25_naive_baseline_v2.json` | Naive 1-Extract baseline (rejected by the 4-page limit) |
| `workflow/*.bak.json` | Source versions needed only if `tools/split3_studio_v2.py` is re-run |
| `expected_outcomes.csv`, `expected_outcomes.json`, `expected_outcomes.sha256` | Pre-registered ground truth and hashes |
| `live_runs/rte25_v3/TC01.json` … `TC24.json` | Raw Playground exports of the 24 live runs |
| `live_runs/rte25_v3/evaluation_summary.json`, `.md` | Strict ground-truth audit |
| `live_runs/rte25_v3/TC01.png, TC07.png, TC10.png, TC15.png, TC19.png, TC20.png, TC22.png, TC23.png, TC24.png` | Playground screenshots (incl. the three error cases) |
| `charts/` | Confusion matrix, safety metrics, architecture diagram (300 DPI) |
| `split_packs_3way/` | **All 24 flagship input packs (72 PDFs, TC01–TC24)**: `_p1` pages 1–2, `_p2` pages 3–4, `_p3` pages 5–7 (the input packs for the 24 live runs. The authors report recovering the original 72 split PDFs without regeneration. Their reported filesystem timestamps precede the live-run timestamps. Per-file hashes for the combined split PDFs were recorded after those runs. The current manifest identifies the 72 files now supplied, and 12 of them match the Git blobs in the pinned public v1.0.0 release. These checks do not independently establish that all 72 files were historically uploaded unchanged; original-file recovery and no-regeneration remain author-reported. Manifest: `split_packs_3way_manifest.sha256`) |
| `split_packs_2way/` | Naive 2-way inputs for TC01, TC07, TC09, TC14, TC15, TC20 (`_d1` pages 1–4, `_d2` pages 5–7) |
| `tools/audit_live_v3.py` | Re-computes the audit from the raw exports |
| `tools/validate_release.py`, `tools/validate_workflow.py` | Schema and Playground-import validation of the shipped workflows and sample packs |
| `tools/build_naive_2way_v2.py`, `tools/build_naive_baseline_v2.py` | Builders of the baselines |
| `tools/split3_studio_v2.py` | Builds the 3-way split packs from merged packs (needs the full `merged_packs/`, not shipped to keep the repo small) |
| `tools/make_charts.py` | Regenerates the charts from `evaluation_summary.json` |
| `reference/KYC-verification.json` | Playground export used as the schema reference |

## 8. Reproduce the audit

```bash
python3 tools/audit_live_v3.py        # rewrites live_runs/rte25_v3/evaluation_summary.{json,md}
sha256sum -c split_packs_3way_manifest.sha256  # verifies all 72 PDFs (TC01–TC24)
python3 tools/validate_release.py              # validates workflows and packs
python3 tools/make_charts.py         # regenerates charts/
```

Requires Python 3 with Pillow, plus `poppler-utils` (`pdfinfo`, `pdftoppm`) for pack checks.
