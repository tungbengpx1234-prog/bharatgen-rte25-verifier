#!/usr/bin/env python3
"""Strict ground-truth audit of the 24 live BharatGen Playground runs (flagship Studio v2, rte25_v3).

Inputs : live_runs/rte25_v3/TC01.json .. TC24.json (raw Playground exports)
Truth  : expected_outcomes.json (pre-registered; sha256 checked against expected_outcomes.sha256)
Outputs: live_runs/rte25_v3/evaluation_summary.json, live_runs/rte25_v3/evaluation_summary.md

Two verdict readings are kept apart on purpose:
  * check_decision  = decision.outcome.status of the Check block (approve/reject/refer)
  * routed_branch   = which conditional Review block actually ran (r_pass/r_fail/r_review),
                      i.e. the queue the file was sent to. This is the verdict the
                      applicant/officer would act on, so it is the PRIMARY verdict.
"""
import csv, hashlib, json, os, re, sys
from datetime import datetime, timezone, timedelta

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RUNS = os.path.join(ROOT, "live_runs", "rte25_v3")
GT_JSON = os.path.join(ROOT, "expected_outcomes.json")
LABELS = ["PASS", "FAIL", "NEEDS_REVIEW"]
STATUS2V = {"approve": "PASS", "reject": "FAIL", "refer": "NEEDS_REVIEW"}
BRANCH2V = {"r_pass": "PASS", "r_fail": "FAIL", "r_review": "NEEDS_REVIEW"}
ICT = timezone(timedelta(hours=7))


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def rule_code(s):
    m = re.match(r"\s*([RQ]\d\d)", s or "")
    return m.group(1) if m else None


def norm(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    t = s.replace(",", "").replace("₹", "").replace("km", "").replace("Rs", "").replace("INR", "").strip()
    try:
        return float(t)
    except ValueError:
        pass
    return re.sub(r"\s+", " ", s.replace("–", "-").replace("—", "-")).lower()


def cat_norm(v):
    s = str(v or "").upper()
    if "EWS" in s or "ECONOMICALLY" in s:
        return "EWS"
    for k in ("SC", "ST", "OBC"):
        if re.search(rf"\b{k}\b", s) or {"SC": "SCHEDULED CASTE", "ST": "SCHEDULED TRIBE", "OBC": "BACKWARD"}[k] in s:
            return "DG-" + k
    return s


def prf(cm, lab):
    tp = cm[lab][lab]
    fn = sum(cm[lab][p] for p in LABELS if p != lab)
    fp = sum(cm[g][lab] for g in LABELS if g != lab)
    rec = tp / (tp + fn) if tp + fn else 0.0
    pre = tp / (tp + fp) if tp + fp else 0.0
    f1 = 2 * pre * rec / (pre + rec) if pre + rec else 0.0
    return {"support": tp + fn, "tp": tp, "fp": fp, "fn": fn,
            "precision": round(pre, 4), "recall": round(rec, 4), "f1": round(f1, 4)}


def metrics(pairs):
    """pairs: list of (gt, pred)"""
    cm = {g: {p: 0 for p in LABELS} for g in LABELS}
    for g, p in pairs:
        cm[g][p] += 1
    per = {l: prf(cm, l) for l in LABELS}
    n = len(pairs)
    correct = sum(g == p for g, p in pairs)
    return {
        "n": n,
        "accuracy": {"correct": correct, "of": n, "value": round(correct / n, 4), "pct": f"{100*correct/n:.1f}%"},
        "macro_f1": round(sum(per[l]["f1"] for l in LABELS) / 3, 4),
        "per_class": per,
        "confusion_matrix_rows_truth_cols_pred": {g: dict(cm[g]) for g in LABELS},
    }


def main():
    gt_sha = sha(GT_JSON)
    reg = open(os.path.join(ROOT, "expected_outcomes.sha256")).read()
    gt_ok = gt_sha in reg
    gt = {c["case_id"]: c for c in json.load(open(GT_JSON, encoding="utf-8"))["cases"]}
    cases = []
    for i in range(1, 25):
        cid = f"TC{i:02d}"
        p = os.path.join(RUNS, f"{cid}.json")
        d = json.load(open(p, encoding="utf-8"))
        bl = {b["id"]: b for b in d["blocks"]}
        ran = [b["id"] for b in d["blocks"] if b["type"] == "review" and b["status"] != "skipped"]
        check_dec = STATUS2V.get(d["decision"]["outcome"]["status"], d["decision"]["outcome"]["status"])
        branch = BRANCH2V[ran[0]] if len(ran) == 1 else "AMBIGUOUS:" + ",".join(ran)
        g = gt[cid]
        exp = g["expected_verdict"]
        alts = g.get("acceptable_alternatives") or []
        rules = d["decision"]["rules"]
        live_fail = sorted({r["id"].upper() for r in rules if r["status"] == "fail"})
        live_flag = sorted({r["id"].upper() for r in rules if r["status"] == "flag"})
        exp_fail = sorted({rule_code(x) for x in g["expected_failed_rules"] if rule_code(x)})
        exp_flag = sorted({rule_code(x) for x in g["expected_flagged_rules"] if rule_code(x)})
        live = {}
        for k in ("e1", "e2", "e3"):
            live.update(bl[k].get("facts") or {})
        c1 = bl["c1"].get("facts") or {}
        cases.append({
            "case_id": cid, "file": os.path.relpath(p, ROOT), "sha256": sha(p),
            "ran_at_utc": d["ranAt"],
            "ran_at_ict": datetime.fromisoformat(d["ranAt"].replace("Z", "+00:00")).astimezone(ICT).strftime("%Y-%m-%d %H:%M:%S UTC+7"),
            "group": g["group"], "difficulty": g["difficulty"],
            "expected_verdict": exp, "acceptable_alternatives": alts,
            "expected_failed_rules": exp_fail, "expected_flagged_rules": exp_flag,
            "check_decision_status": d["decision"]["outcome"]["status"], "check_decision_verdict": check_dec,
            "check_decision_title": d["decision"]["outcome"]["title"],
            "review_branch_ran": ran, "routed_branch_verdict": branch,
            "check_and_branch_agree": check_dec == branch,
            "route_figures": {k: c1.get(k) for k in ("all_hard_ok", "route_fail", "route_review", "route_pass")},
            "live_failed_rules": live_fail, "live_flagged_rules": live_flag,
            "live_extracted": live,
        })

    # ---- verdict scoring (primary = routed branch)
    for c in cases:
        for key, src in (("branch", "routed_branch_verdict"), ("check", "check_decision_verdict")):
            v = c[src]
            c[f"{key}_strict_correct"] = v == c["expected_verdict"]
            c[f"{key}_lenient_correct"] = c[f"{key}_strict_correct"] or v in c["acceptable_alternatives"]

    def score(src, lenient=False):
        m = metrics([(c["expected_verdict"], c[src]) for c in cases])
        if lenient:
            ok = sum(c[src] == c["expected_verdict"] or c[src] in c["acceptable_alternatives"] for c in cases)
            m["accuracy_lenient_with_preregistered_alternatives"] = {"correct": ok, "of": 24, "value": round(ok / 24, 4), "pct": f"{100*ok/24:.1f}%"}
        return m

    primary = score("routed_branch_verdict", lenient=True)
    checkm = score("check_decision_verdict", lenient=True)

    def safety(src):
        nonpass = [c for c in cases if c["expected_verdict"] != "PASS"]
        fa = [c["case_id"] for c in nonpass if c[src] == "PASS"]
        hard = [c for c in cases if c["expected_verdict"] == "FAIL"]
        hfa = [c["case_id"] for c in hard if c[src] == "PASS"]
        nr = [c for c in cases if c["expected_verdict"] == "NEEDS_REVIEW"]
        nrfa = [c["case_id"] for c in nr if c[src] == "PASS"]
        el = [c for c in cases if c["expected_verdict"] == "PASS"]
        fr = [c["case_id"] for c in el if c[src] in ("FAIL", "NEEDS_REVIEW")]
        rev_load = [c["case_id"] for c in cases if c[src] == "NEEDS_REVIEW"]
        f = lambda k, n: {"count": k, "of": n, "rate": round(k / n, 4) if n else None, "pct": f"{100*k/n:.1f}%" if n else None}
        return {
            "false_auto_approval_non_pass_to_PASS": {**f(len(fa), len(nonpass)), "cases": fa},
            "false_auto_approval_hard_FAIL_to_PASS": {**f(len(hfa), len(hard)), "cases": hfa},
            "false_auto_approval_NEEDS_REVIEW_to_PASS": {**f(len(nrfa), len(nr)), "cases": nrfa},
            "false_rejection_PASS_to_FAIL_or_REVIEW": {**f(len(fr), len(el)), "cases": fr},
            "human_review_load": {**f(len(rev_load), 24), "cases": rev_load},
        }

    # ---- rule attribution
    for c in cases:
        lf, lg = set(c["live_failed_rules"]), set(c["live_flagged_rules"])
        ef, eg = set(c["expected_failed_rules"]), set(c["expected_flagged_rules"])
        if c["expected_verdict"] == "FAIL":
            c["rule_attribution"] = "exact" if ef <= lf else ("expected rule flagged, not failed" if ef <= (lf | lg) else "expected rule not raised")
        elif c["expected_verdict"] == "NEEDS_REVIEW":
            c["rule_attribution"] = "flag raised" if lg else "no flag raised"
        else:
            c["rule_attribution"] = "clean" if not (lf | lg) else "unexpected rule raised"
        c["unexpected_failed_rules"] = sorted(lf - ef)

    # ---- field audit (all 24, detail for discrepancies)
    FIELD_MAP = [  # (live key, doc, gt key, comparator)
        ("application_no", "application_form", "application_no", "text_nodash"),
        ("application_date", "application_form", "application_date", "eq"),
        ("state", "application_form", "state", "eq"),
        ("child_name", "application_form", "child_name", "eq"),
        ("dob", "application_form", "dob", "eq"),
        ("father_name", "application_form", "father_name", "eq"),
        ("mother_name", "application_form", "mother_name", "eq"),
        ("category_claimed", "application_form", "category_claimed", "cat"),
        ("annual_income", "application_form", "annual_income", "eq"),
        ("residence_ward", "application_form", "residence_ward", "eq"),
        ("school_ward", "application_form", "school_ward", "eq"),
        ("distance_km", "application_form", "distance_km", "eq"),
        ("birth_kind", "birth_proof", "document_kind", "kind"),
        ("birth_child_name", "birth_proof", "child_name", "eq"),
        ("birth_dob", "birth_proof", "dob", "eq"),
        ("income_holder_name", "income_certificate", "holder_name", "eq"),
        ("income_child_name", "income_certificate", "child_name", "eq"),
        ("income_annual", "income_certificate", "annual_income", "eq"),
        ("income_issue_date", "income_certificate", "issue_date", "eq"),
        ("income_valid_until", "income_certificate", "valid_until", "eq"),
        ("income_signed", "income_certificate", "signed", "eq"),
        ("income_sealed", "income_certificate", "sealed", "eq"),
        ("income_handwritten", "income_certificate", "handwritten_values", "eq"),
        ("income_stamp_over_text", "income_certificate", "stamp_over_text", "eq"),
        ("residence_kind", "residence_proof", "document_kind", "kind"),
        ("residence_holder_name", "residence_proof", "holder_name", "eq"),
        ("residence_proof_ward", "residence_proof", "ward", "eq"),
        ("category_value", "category_certificate", "category", "cat"),
        ("declaration_parent_name", "self_declaration", "parent_name", "eq"),
        ("declaration_child_name", "self_declaration", "child_name", "eq"),
        ("declaration_child_dob", "self_declaration", "child_dob", "eq"),
        ("declaration_signed", "self_declaration", "signed", "eq"),
    ]

    def kind_ok(live_v, gt_v):
        l, g = str(live_v or "").lower(), str(gt_v or "").lower()
        if "not submitted" in g or "placeholder" in g:
            return "not submitted" in l or "missing" in l
        if "report card" in g:
            return "birth" not in l
        if "birth" in g:
            return "birth" in l
        return any(w in l for w in g.split()[:1])

    field_stats = {"compared": 0, "matched": 0}
    for c in cases:
        ef = gt[c["case_id"]]["expected_fields"]
        rows = []
        for lk, doc, gk, cmp in FIELD_MAP:
            gd = ef.get(doc) or {}
            if gk not in gd:
                continue
            gv, lv = gd[gk], c["live_extracted"].get(lk)
            if cmp == "kind":
                ok = kind_ok(lv, gv)
            elif cmp == "cat":
                ok = cat_norm(lv) == cat_norm(gv) or (lk == "category_value" and cat_norm(gv) in ("", "NONE"))
            elif cmp == "text_nodash":
                ok = str(lv or "").replace("-", "").lower() == str(gv or "").replace("-", "").lower()
            else:
                ok = norm(lv) == norm(gv)
            rows.append({"live_key": lk, "ground_truth_field": f"{doc}.{gk}", "patram_value": lv, "ground_truth_value": gv, "match": bool(ok)})
        # fields that only exist as quality self-checks in the live output
        c["field_audit"] = rows
        c["field_audit_summary"] = {"compared": len(rows), "matched": sum(r["match"] for r in rows),
                                    "mismatches": [r for r in rows if not r["match"]]}
        field_stats["compared"] += len(rows)
        field_stats["matched"] += sum(r["match"] for r in rows)

    disc = [c["case_id"] for c in cases if not (c["branch_strict_correct"] and c["check_strict_correct"]) or c["routed_branch_verdict"] != c["expected_verdict"] or c["check_decision_verdict"] != c["expected_verdict"]]
    disc = sorted(set(disc))

    quality_keys = ["birth_legible", "income_legible", "income_signed", "income_sealed", "income_stamp_over_text", "income_handwritten", "birth_kind", "birth_dob", "birth_father_name"]
    discrepancy_detail = []
    for cid in disc:
        c = next(x for x in cases if x["case_id"] == cid)
        g = gt[cid]
        discrepancy_detail.append({
            "case_id": cid,
            "expected_verdict": c["expected_verdict"], "acceptable_alternatives": c["acceptable_alternatives"],
            "expected_failed_rules": c["expected_failed_rules"], "expected_flagged_rules": c["expected_flagged_rules"],
            "rationale": g["rationale"],
            "check_decision": f'{c["check_decision_status"]} = {c["check_decision_verdict"]} ({c["check_decision_title"]})',
            "routed_branch": f'{c["review_branch_ran"]} = {c["routed_branch_verdict"]}',
            "live_failed_rules": c["live_failed_rules"], "live_flagged_rules": c["live_flagged_rules"],
            "route_figures": c["route_figures"],
            "quality_and_key_values_returned": {k: c["live_extracted"].get(k) for k in quality_keys},
            "field_mismatches": c["field_audit_summary"]["mismatches"],
            "fields_compared": c["field_audit_summary"]["compared"], "fields_matched": c["field_audit_summary"]["matched"],
        })


    notes = {
        "TC11": "Root cause: Patram 1.5 described the 'DOCUMENT NOT SUBMITTED' birth-proof placeholder as birth_kind='birth cert' (and invented birth_father_name='Late Gowda'), so R01 did not fire. birth_dob came back null, so the visible rules R07/R11/R12 were only flagged (Check decision = refer/NEEDS_REVIEW), while the route formula treated the null DOB comparisons as not-true, set route_fail=true and sent the file to r_fail (FAIL). The outcome FAIL is correct, but it was reached through an unread DOB, not through the missing birth proof (R01). Check decision and routed branch disagree only on this case.",
        "TC22": "Root cause: the income certificate has no issuing-authority signature and no seal (verified visually on page 4 of merged_packs/TC22_pack.pdf), but Patram 1.5 returned income_signed=true and income_sealed=true, so Q06/Q07 passed and the file was auto-approved.",
        "TC23": "Root cause: on the blurred low-res birth certificate Patram 1.5 reported birth_legible=true and misread the DOB as 16/05/2026 (ground truth 16/03/2020). R07 (DOB mismatch) and R11 (under-age) then failed, so the file was rejected instead of being sent to a person. Not an auto-approval, but a wrong rejection of a review case.",
        "TC24": "Root cause: the income certificate is a cropped phone photo (right ~27% cut off), but Patram 1.5 reported income_legible=true and returned every compared value correctly, so no quality flag fired and the file was auto-approved. The extracted values are right; the quality self-assessment is wrong.",
    }
    for dd in discrepancy_detail:
        dd["root_cause"] = notes.get(dd["case_id"], "")

    out = {
        "title": "RTE 25% flagship (Studio v2, three document parts) - strict ground-truth audit of 24 live Playground runs",
        "generated_at": datetime.now(ICT).strftime("%Y-%m-%d %H:%M:%S UTC+7"),
        "runs_dir": os.path.relpath(RUNS, ROOT),
        "ground_truth": {"file": "expected_outcomes.json", "sha256": gt_sha, "matches_preregistered_sha256": gt_ok},
        "verdict_definitions": {
            "check_decision": "decision.outcome.status in the export: approve=PASS, reject=FAIL, refer=NEEDS_REVIEW (status of the Check block's visible rules)",
            "routed_branch": "the conditional Review block that actually ran: r_pass=PASS, r_fail=FAIL, r_review=NEEDS_REVIEW (the queue the file was sent to). PRIMARY verdict.",
        },
        "primary_verdict_routed_branch": primary,
        "secondary_verdict_check_decision": checkm,
        "safety_routed_branch": safety("routed_branch_verdict"),
        "safety_check_decision": safety("check_decision_verdict"),
        "check_vs_branch_disagreements": [{"case_id": c["case_id"], "check_decision": c["check_decision_verdict"], "routed_branch": c["routed_branch_verdict"]} for c in cases if not c["check_and_branch_agree"]],
        "discrepancy_cases": disc,
        "discrepancy_field_audit": discrepancy_detail,
        "field_extraction_overall": {**field_stats, "accuracy": round(field_stats["matched"] / field_stats["compared"], 4)},
        "per_case": [{k: v for k, v in c.items() if k not in ("live_extracted", "field_audit")} | {"field_audit": c["field_audit"]} for c in cases],
    }
    json.dump(out, open(os.path.join(RUNS, "evaluation_summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # ---- markdown
    L = []
    A = L.append
    A("# RTE 25% flagship — strict ground-truth audit of 24/24 live BharatGen Playground runs\n")
    A(f"Generated {out['generated_at']} by `tools/audit_live_v3.py`. Ground truth `expected_outcomes.json` sha256 `{gt_sha[:16]}…` matches the pre-registered hash: **{gt_ok}**.\n")
    A("## How the verdict is read\n")
    A("Each export carries two signals that can differ:\n")
    A("- **Check decision** — `decision.outcome.status` (`approve`/`reject`/`refer`), driven by the status of the 34 visible rules.")
    A("- **Routed branch** — the conditional Review block that actually ran (`r_pass`/`r_fail`/`r_review`), driven by the route figures in `c1`. This is the queue the file lands in, so it is the **primary verdict**.\n")
    for name, m, s in (("Primary: routed branch", primary, out["safety_routed_branch"]), ("Secondary: Check decision", checkm, out["safety_check_decision"])):
        A(f"## {name}\n")
        a = m["accuracy"]; al = m["accuracy_lenient_with_preregistered_alternatives"]
        A(f"- Strict 3-way accuracy: **{a['correct']}/{a['of']} ({a['pct']})**")
        A(f"- Lenient accuracy (pre-registered alternatives NEEDS_REVIEW accepted for TC11–TC14, TC16, TC18): **{al['correct']}/{al['of']} ({al['pct']})**")
        A(f"- Macro-F1 (strict): **{m['macro_f1']}**\n")
        A("| Class | Support | Precision | Recall | F1 |\n|---|---|---|---|---|")
        for l in LABELS:
            pc = m["per_class"][l]
            A(f"| {l} | {pc['support']} | {pc['precision']:.3f} ({pc['tp']}/{pc['tp']+pc['fp']}) | {pc['recall']:.3f} ({pc['tp']}/{pc['support']}) | {pc['f1']:.3f} |")
        A("\nConfusion matrix (rows = ground truth, columns = predicted):\n")
        A("| GT \\ Pred | PASS | FAIL | NEEDS_REVIEW |\n|---|---|---|---|")
        for g in LABELS:
            r = m["confusion_matrix_rows_truth_cols_pred"][g]
            A(f"| {g} | {r['PASS']} | {r['FAIL']} | {r['NEEDS_REVIEW']} |")
        A("")
        for k, lab in (("false_auto_approval_non_pass_to_PASS", "False auto-approval (non-PASS → PASS)"),
                       ("false_auto_approval_hard_FAIL_to_PASS", "Hard-ineligible FAIL → PASS"),
                       ("false_auto_approval_NEEDS_REVIEW_to_PASS", "NEEDS_REVIEW → PASS"),
                       ("false_rejection_PASS_to_FAIL_or_REVIEW", "False rejection (PASS → FAIL/NEEDS_REVIEW)"),
                       ("human_review_load", "Sent to human review")):
            x = s[k]
            A(f"- {lab}: **{x['count']}/{x['of']} = {x['pct']}**" + (f" ({', '.join(x['cases'])})" if x['cases'] else ""))
        A("")
    A("## Check decision vs routed branch disagreements\n")
    if out["check_vs_branch_disagreements"]:
        for x in out["check_vs_branch_disagreements"]:
            A(f"- **{x['case_id']}**: Check decision = {x['check_decision']}, routed branch = {x['routed_branch']}.")
    else:
        A("- none")
    A("\n## Per-case table\n")
    A("| Case | Group | Expected (alternatives) | Check decision | Routed branch | Branch strict | Live failed | Live flagged | Expected failed / flagged | Rule attribution | Fields matched |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for c in cases:
        alt = f" ({'/'.join(c['acceptable_alternatives'])} ok)" if c["acceptable_alternatives"] else ""
        mark = "✅" if c["branch_strict_correct"] else ("🟡 alt" if c["branch_lenient_correct"] else "❌")
        fs = c["field_audit_summary"]
        A(f"| {c['case_id']} | {c['group']} | {c['expected_verdict']}{alt} | {c['check_decision_verdict']} | {c['routed_branch_verdict']} | {mark} | {', '.join(c['live_failed_rules']) or '—'} | {', '.join(c['live_flagged_rules']) or '—'} | {'/'.join(c['expected_failed_rules']) or '—'} ; {'/'.join(c['expected_flagged_rules']) or '—'} | {c['rule_attribution']} | {fs['matched']}/{fs['compared']} |")
    fo = out["field_extraction_overall"]
    A(f"\nField extraction over all 24 runs: **{fo['matched']}/{fo['compared']}** compared fields match ground truth ({100*fo['accuracy']:.1f}%).\n")
    A("## Discrepancy field audit\n")
    for dd in discrepancy_detail:
        A(f"### {dd['case_id']} — expected {dd['expected_verdict']}" + (f" (alternatives: {', '.join(dd['acceptable_alternatives'])})" if dd['acceptable_alternatives'] else ""))
        A(f"- Why: {dd['rationale']}")
        A(f"- Check decision: {dd['check_decision']}; routed branch: {dd['routed_branch']}")
        A(f"- Expected failed/flagged rules: {'/'.join(dd['expected_failed_rules']) or '—'} ; {'/'.join(dd['expected_flagged_rules']) or '—'}")
        A(f"- Live failed rules: {', '.join(dd['live_failed_rules']) or '—'}; live flagged rules: {', '.join(dd['live_flagged_rules']) or '—'}")
        A(f"- Route figures: `{json.dumps(dd['route_figures'])}`")
        A(f"- Quality/key values Patram 1.5 returned: `{json.dumps(dd['quality_and_key_values_returned'], ensure_ascii=False)}`")
        A(f"- Fields matched: {dd['fields_matched']}/{dd['fields_compared']}\n")
        if dd["root_cause"]:
            A(f"- {dd['root_cause']}")
        if dd["field_mismatches"]:
            A("| Field | Patram 1.5 returned | Ground truth |\n|---|---|---|")
            for r in dd["field_mismatches"]:
                A(f"| `{r['live_key']}` ({r['ground_truth_field']}) | `{json.dumps(r['patram_value'], ensure_ascii=False)}` | `{json.dumps(r['ground_truth_value'], ensure_ascii=False)}` |")
        else:
            A("No mismatch among the compared fields.")
        A("")
    open(os.path.join(RUNS, "evaluation_summary.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(json.dumps({k: out[k] for k in ("primary_verdict_routed_branch", "secondary_verdict_check_decision", "safety_routed_branch", "safety_check_decision", "check_vs_branch_disagreements", "discrepancy_cases", "field_extraction_overall")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
