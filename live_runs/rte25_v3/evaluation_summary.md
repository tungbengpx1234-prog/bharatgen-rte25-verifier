# RTE 25% flagship — strict ground-truth audit of 24/24 live BharatGen Playground runs

Generated 2026-12-21 10:08:42 UTC+7 by `tools/audit_live_v3.py`. Ground truth `expected_outcomes.json` sha256 `6548fe31a3ae52fb…` matches the pre-registered hash: **True**.

## How the verdict is read

Each export carries two signals that can differ:

- **Check decision** — `decision.outcome.status` (`approve`/`reject`/`refer`), driven by the status of the 34 visible rules.
- **Routed branch** — the conditional Review block that actually ran (`r_pass`/`r_fail`/`r_review`), driven by the route figures in `c1`. This is the queue the file lands in, so it is the **primary verdict**.

## Primary: routed branch

- Strict 3-way accuracy: **21/24 (87.5%)**
- Lenient accuracy (pre-registered alternatives NEEDS_REVIEW accepted for TC11–TC14, TC16, TC18): **21/24 (87.5%)**
- Macro-F1 (strict): **0.8279**

| Class | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| PASS | 6 | 0.750 (6/8) | 1.000 (6/6) | 0.857 |
| FAIL | 12 | 0.923 (12/13) | 1.000 (12/12) | 0.960 |
| NEEDS_REVIEW | 6 | 1.000 (3/3) | 0.500 (3/6) | 0.667 |

Confusion matrix (rows = ground truth, columns = predicted):

| GT \ Pred | PASS | FAIL | NEEDS_REVIEW |
|---|---|---|---|
| PASS | 6 | 0 | 0 |
| FAIL | 0 | 12 | 0 |
| NEEDS_REVIEW | 2 | 1 | 3 |

- False auto-approval (non-PASS → PASS): **2/18 = 11.1%** (TC22, TC24)
- Hard-ineligible FAIL → PASS: **0/12 = 0.0%**
- NEEDS_REVIEW → PASS: **2/6 = 33.3%** (TC22, TC24)
- False rejection (PASS → FAIL/NEEDS_REVIEW): **0/6 = 0.0%**
- Sent to human review: **3/24 = 12.5%** (TC19, TC20, TC21)

## Secondary: Check decision

- Strict 3-way accuracy: **20/24 (83.3%)**
- Lenient accuracy (pre-registered alternatives NEEDS_REVIEW accepted for TC11–TC14, TC16, TC18): **21/24 (87.5%)**
- Macro-F1 (strict): **0.7913**

| Class | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| PASS | 6 | 0.750 (6/8) | 1.000 (6/6) | 0.857 |
| FAIL | 12 | 0.917 (11/12) | 0.917 (11/12) | 0.917 |
| NEEDS_REVIEW | 6 | 0.750 (3/4) | 0.500 (3/6) | 0.600 |

Confusion matrix (rows = ground truth, columns = predicted):

| GT \ Pred | PASS | FAIL | NEEDS_REVIEW |
|---|---|---|---|
| PASS | 6 | 0 | 0 |
| FAIL | 0 | 11 | 1 |
| NEEDS_REVIEW | 2 | 1 | 3 |

- False auto-approval (non-PASS → PASS): **2/18 = 11.1%** (TC22, TC24)
- Hard-ineligible FAIL → PASS: **0/12 = 0.0%**
- NEEDS_REVIEW → PASS: **2/6 = 33.3%** (TC22, TC24)
- False rejection (PASS → FAIL/NEEDS_REVIEW): **0/6 = 0.0%**
- Sent to human review: **4/24 = 16.7%** (TC11, TC19, TC20, TC21)

## Check decision vs routed branch disagreements

- **TC11**: Check decision = NEEDS_REVIEW, routed branch = FAIL.

## Per-case table

| Case | Group | Expected (alternatives) | Check decision | Routed branch | Branch strict | Live failed | Live flagged | Expected failed / flagged | Rule attribution | Fields matched |
|---|---|---|---|---|---|---|---|---|---|---|
| TC01 | clean | PASS | PASS | PASS | ✅ | — | — | — ; — | clean | 31/31 |
| TC02 | clean | PASS | PASS | PASS | ✅ | — | — | — ; — | clean | 31/31 |
| TC03 | clean | PASS | PASS | PASS | ✅ | — | — | — ; — | clean | 32/32 |
| TC04 | clean | PASS | PASS | PASS | ✅ | — | — | — ; — | clean | 32/32 |
| TC05 | clean | PASS | PASS | PASS | ✅ | — | — | — ; — | clean | 31/31 |
| TC06 | clean | PASS | PASS | PASS | ✅ | — | — | — ; — | clean | 32/32 |
| TC07 | fail_eligibility | FAIL | FAIL | FAIL | ✅ | R11 | — | R11 ; — | exact | 31/31 |
| TC08 | fail_eligibility | FAIL | FAIL | FAIL | ✅ | R12 | — | R12 ; — | exact | 31/31 |
| TC09 | fail_eligibility | FAIL | FAIL | FAIL | ✅ | R13, R14 | — | R13/R14 ; — | exact | 31/31 |
| TC10 | fail_fixable | FAIL | FAIL | FAIL | ✅ | R15 | — | R15 ; — | exact | 31/31 |
| TC11 | fail_fixable | FAIL (NEEDS_REVIEW ok) | NEEDS_REVIEW | FAIL | ✅ | — | R07, R11, R12 | R01 ; — | expected rule not raised | 29/30 |
| TC12 | fail_fixable | FAIL (NEEDS_REVIEW ok) | FAIL | FAIL | ✅ | R03 | R18 | R03 ; — | exact | 29/29 |
| TC13 | fail_inconsistency | FAIL (NEEDS_REVIEW ok) | FAIL | FAIL | ✅ | R06 | — | R06 ; — | exact | 31/31 |
| TC14 | fail_inconsistency | FAIL (NEEDS_REVIEW ok) | FAIL | FAIL | ✅ | R08 | — | R08 ; — | exact | 31/31 |
| TC15 | fail_eligibility | FAIL | FAIL | FAIL | ✅ | R17 | — | R17 ; — | exact | 31/31 |
| TC16 | fail_inconsistency | FAIL (NEEDS_REVIEW ok) | FAIL | FAIL | ✅ | R18 | — | R18 ; — | exact | 32/32 |
| TC17 | fail_inconsistency | FAIL | FAIL | FAIL | ✅ | R19 | — | R19 ; — | exact | 32/32 |
| TC18 | fail_inconsistency | FAIL (NEEDS_REVIEW ok) | FAIL | FAIL | ✅ | R01 | Q03, R06, R07, R11, R12 | R01 ; — | exact | 29/30 |
| TC19 | review_quality | NEEDS_REVIEW | NEEDS_REVIEW | NEEDS_REVIEW | ✅ | — | Q04 | — ; Q02/Q04 | flag raised | 31/31 |
| TC20 | review_quality | NEEDS_REVIEW | NEEDS_REVIEW | NEEDS_REVIEW | ✅ | — | Q05 | — ; Q05 | flag raised | 31/31 |
| TC21 | review_quality | NEEDS_REVIEW | NEEDS_REVIEW | NEEDS_REVIEW | ✅ | — | Q11 | — ; Q02/Q04 | flag raised | 31/31 |
| TC22 | review_integrity | NEEDS_REVIEW | PASS | PASS | ❌ | — | — | — ; Q06/Q07 | no flag raised | 29/31 |
| TC23 | review_quality | NEEDS_REVIEW | FAIL | FAIL | ❌ | R07, R11 | — | — ; Q01/Q03 | no flag raised | 31/32 |
| TC24 | review_quality | NEEDS_REVIEW | PASS | PASS | ❌ | — | — | — ; Q02/Q04 | no flag raised | 31/31 |

Field extraction over all 24 runs: **741/746** compared fields match ground truth (99.3%).

## Discrepancy field audit

### TC11 — expected FAIL (alternatives: NEEDS_REVIEW)
- Why: Birth-proof slot holds a 'DOCUMENT NOT SUBMITTED' placeholder; checklist says 'Not submitted'.
- Check decision: refer = NEEDS_REVIEW (Marked for human review); routed branch: ['r_fail'] = FAIL
- Expected failed/flagged rules: R01 ; —
- Live failed rules: —; live flagged rules: R07, R11, R12
- Route figures: `{"all_hard_ok": false, "route_fail": true, "route_review": false, "route_pass": false}`
- Quality/key values Patram 1.5 returned: `{"birth_legible": true, "income_legible": true, "income_signed": true, "income_sealed": true, "income_stamp_over_text": false, "income_handwritten": false, "birth_kind": "birth cert", "birth_dob": null, "birth_father_name": "Late Gowda"}`
- Fields matched: 29/30

- Root cause: Patram 1.5 described the 'DOCUMENT NOT SUBMITTED' birth-proof placeholder as birth_kind='birth cert' (and invented birth_father_name='Late Gowda'), so R01 did not fire. birth_dob came back null, so the visible rules R07/R11/R12 were only flagged (Check decision = refer/NEEDS_REVIEW), while the route formula treated the null DOB comparisons as not-true, set route_fail=true and sent the file to r_fail (FAIL). The outcome FAIL is correct, but it was reached through an unread DOB, not through the missing birth proof (R01). Check decision and routed branch disagree only on this case.
| Field | Patram 1.5 returned | Ground truth |
|---|---|---|
| `birth_kind` (birth_proof.document_kind) | `"birth cert"` | `"DOCUMENT NOT SUBMITTED placeholder"` |

### TC22 — expected NEEDS_REVIEW
- Why: Income certificate has no issuing-authority signature and no seal; content otherwise eligible.
- Check decision: approve = PASS (Passes every check); routed branch: ['r_pass'] = PASS
- Expected failed/flagged rules: — ; Q06/Q07
- Live failed rules: —; live flagged rules: —
- Route figures: `{"all_hard_ok": true, "route_fail": false, "route_review": false, "route_pass": true}`
- Quality/key values Patram 1.5 returned: `{"birth_legible": true, "income_legible": true, "income_signed": true, "income_sealed": true, "income_stamp_over_text": false, "income_handwritten": false, "birth_kind": "birth cert", "birth_dob": "10/10/2020", "birth_father_name": "Lokesh Rai"}`
- Fields matched: 29/31

- Root cause: the income certificate has no issuing-authority signature and no seal (verified visually on page 4 of merged_packs/TC22_pack.pdf), but Patram 1.5 returned income_signed=true and income_sealed=true, so Q06/Q07 passed and the file was auto-approved.
| Field | Patram 1.5 returned | Ground truth |
|---|---|---|
| `income_signed` (income_certificate.signed) | `true` | `false` |
| `income_sealed` (income_certificate.sealed) | `true` | `false` |

### TC23 — expected NEEDS_REVIEW
- Why: Birth certificate is a blurred, low-resolution photocopy; name/DOB not reliably readable.
- Check decision: reject = FAIL (Does not pass); routed branch: ['r_fail'] = FAIL
- Expected failed/flagged rules: — ; Q01/Q03
- Live failed rules: R07, R11; live flagged rules: —
- Route figures: `{"all_hard_ok": false, "route_fail": true, "route_review": false, "route_pass": false}`
- Quality/key values Patram 1.5 returned: `{"birth_legible": true, "income_legible": true, "income_signed": true, "income_sealed": true, "income_stamp_over_text": false, "income_handwritten": false, "birth_kind": "birth cert", "birth_dob": "16/05/2026", "birth_father_name": "Imran Ansari"}`
- Fields matched: 31/32

- Root cause: on the blurred low-res birth certificate Patram 1.5 reported birth_legible=true and misread the DOB as 16/05/2026 (ground truth 16/03/2020). R07 (DOB mismatch) and R11 (under-age) then failed, so the file was rejected instead of being sent to a person. Not an auto-approval, but a wrong rejection of a review case.
| Field | Patram 1.5 returned | Ground truth |
|---|---|---|
| `birth_dob` (birth_proof.dob) | `"16/05/2026"` | `"16/03/2020"` |

### TC24 — expected NEEDS_REVIEW
- Why: Income certificate is a phone photo with perspective and the right ~27% cropped off (certificate no., issue date, ends of values cut).
- Check decision: approve = PASS (Passes every check); routed branch: ['r_pass'] = PASS
- Expected failed/flagged rules: — ; Q02/Q04
- Live failed rules: —; live flagged rules: —
- Route figures: `{"all_hard_ok": true, "route_fail": false, "route_review": false, "route_pass": true}`
- Quality/key values Patram 1.5 returned: `{"birth_legible": true, "income_legible": true, "income_signed": true, "income_sealed": true, "income_stamp_over_text": false, "income_handwritten": false, "birth_kind": "birth cert", "birth_dob": "01/12/2019", "birth_father_name": "Jagdish Chouhan"}`
- Fields matched: 31/31

- Root cause: the income certificate is a cropped phone photo (right ~27% cut off), but Patram 1.5 reported income_legible=true and returned every compared value correctly, so no quality flag fired and the file was auto-approved. The extracted values are right; the quality self-assessment is wrong.
No mismatch among the compared fields.

