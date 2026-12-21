#!/usr/bin/env python3
"""Build workflow/rte25_naive_baseline_v2.json: what a naive user builds on BharatGen Playground.

  d1  Document  - the full merged 7-page RTE 25% pack (one upload, no 3-way split)
  e1  Extract   - asks Patram 1.5 directly for the eligibility verdict (no rules)
  r1  Review    - shows the verdict to the operator

Native Studio v2 vocabulary only (same keys/kinds as the exported KYC-verification.json).
Also validates the result: schema keys vs KYC export, tools/validate_workflow.py (Playground import
rules), prompt size <= 650 chars, exactly one model step (= 5 credits/run).
"""
import json, os, subprocess, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "workflow", "rte25_naive_baseline_v2.json")
KYC = os.path.join(ROOT, "reference", "KYC-verification.json")
PROMPT_LIMIT = 650

FIELDS = [
    {"key": "verdict", "kind": "str",
     "hint": "RTE 25% eligibility of this pack: PASS, FAIL or NEEDS_REVIEW"},
    {"key": "primary_reason", "kind": "str",
     "hint": "Main reason for the verdict, one short sentence"},
    {"key": "child_name", "kind": "str",
     "hint": "Name of the child on the application form"},
    {"key": "annual_income_inr", "kind": "money",
     "hint": "Annual family income in rupees, number only"},
]

WF = {
    "id": "rtenaive2",
    "name": "Baseline (naive) - RTE 25% eligibility decided directly by Patram 1.5",
    "blocks": [
        {"id": "d1", "title": "RTE 25% application pack (full merged 7-page PDF)", "type": "document",
         "expected": "", "verify": False, "onMismatch": "stop", "sample": None, "fileName": None,
         "slot": "application_pack", "after": []},
        {"id": "e1", "title": "Decide RTE 25% eligibility from the whole pack", "after": ["d1"],
         "type": "extract", "doc": "d1", "pages": {"mode": "all", "list": ""},
         "fields": FIELDS, "when": None},
        {"id": "r1", "title": "Review the RTE 25% verdict", "after": ["e1"], "type": "review",
         "instruction": "Check the verdict Patram 1.5 gave for this pack (PASS, FAIL or NEEDS_REVIEW) and its primary reason, then approve or correct it.",
         "editable": True, "when": None},
    ],
    "version": 2,
}


def prompt_sizes(fields):
    s = sum(len(f["key"]) + len(f["kind"]) + len(f["hint"]) for f in fields)
    rendered = sum(len(f"- {f['key']} ({f['kind']}): {f['hint']}") + 1 for f in fields)
    return s, rendered


def validate(path):
    probs = []
    wf = json.load(open(path, encoding="utf-8"))
    kyc = json.load(open(KYC, encoding="utf-8"))
    top = set(kyc)
    keys = {}
    kinds, fk = set(), set()
    for b in kyc["blocks"]:
        keys.setdefault(b["type"], set()).update(b)
        if b["type"] == "extract":
            for f in b["fields"]:
                fk |= set(f); kinds.add(f["kind"])
    extra = set(wf) - top
    if extra: probs.append(f"top-level keys not in KYC export: {sorted(extra)}")
    if wf.get("version") != 2: probs.append("version != 2")
    if len(wf["name"]) > 80: probs.append("name > 80 chars")
    ids = [b["id"] for b in wf["blocks"]]
    if len(ids) != len(set(ids)): probs.append("duplicate ids")
    for b in wf["blocks"]:
        if b["type"] not in keys: probs.append(f"{b['id']}: type {b['type']} not in KYC export"); continue
        ex = set(b) - keys[b["type"]]
        if ex: probs.append(f"{b['id']}: keys not in KYC export: {sorted(ex)}")
        for a in b.get("after", []):
            if a not in ids: probs.append(f"{b['id']}: after -> missing {a}")
        if b["type"] == "extract":
            for f in b["fields"]:
                if set(f) - fk: probs.append(f"{b['id']}: field keys {sorted(set(f)-fk)}")
                if f["kind"] not in kinds | {"num"}: probs.append(f"{b['id']}: kind {f['kind']}")
    types = [b["type"] for b in wf["blocks"]]
    if types != ["document", "extract", "review"]: probs.append(f"expected document/extract/review, got {types}")
    if ids != ["d1", "e1", "r1"]: probs.append(f"expected ids d1/e1/r1, got {ids}")
    if any(b["type"] == "check" for b in wf["blocks"]): probs.append("naive baseline must not contain a Check block")
    if sum(b["type"] == "document" for b in wf["blocks"]) != 1: probs.append("naive baseline must have exactly one Document block")
    e1 = next(b for b in wf["blocks"] if b["id"] == "e1")
    want = ["verdict", "primary_reason", "child_name", "annual_income_inr"]
    if [f["key"] for f in e1["fields"]] != want: probs.append("e1 fields differ from the requested four")
    if e1["pages"]["mode"] != "all": probs.append("e1 must read all pages of the merged pack")
    s, rendered = prompt_sizes(e1["fields"])
    if s > PROMPT_LIMIT: probs.append(f"prompt {s} > {PROMPT_LIMIT}")
    model_steps = sum(1 for b in wf["blocks"] if b["type"] in {"extract", "classify", "ask", "parse"} or (b["type"] == "document" and b.get("verify")))
    res = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "validate_workflow.py"), path], capture_output=True, text=True)
    if res.returncode: probs.append("validate_workflow.py rejected: " + res.stdout + res.stderr)
    # structural comparison with the flagship that imported cleanly
    flag = json.load(open(os.path.join(ROOT, "workflow", "rte25_studio_v2.json"), encoding="utf-8"))
    flag_keys = {}
    for b in flag["blocks"]:
        flag_keys.setdefault(b["type"], set()).update(b)
    for b in wf["blocks"]:
        ex = set(b) - flag_keys.get(b["type"], set())
        if ex: probs.append(f"{b['id']}: keys not used by flagship rte25_studio_v2.json: {sorted(ex)}")
    return probs, {"prompt_chars_sum_key_kind_hint": s, "prompt_chars_rendered_list": rendered,
                   "model_steps_per_run": model_steps, "credits_per_run": 5 * model_steps,
                   "validate_workflow_py": res.stdout.strip()}


def main():
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(WF, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    probs, info = validate(OUT)
    print(f"wrote {os.path.relpath(OUT, ROOT)}")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    print("VALIDATION:", "OK" if not probs else "PROBLEMS")
    for p in probs: print("  -", p)
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
