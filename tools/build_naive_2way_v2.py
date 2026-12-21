#!/usr/bin/env python3
"""Build the 2-Extract naive baseline (Studio v2) and its 2-way PDF splits.

Why 2 extracts: BharatGen Playground rejects a question over more than 4 pages
(HTTP 400 "A question can include up to 4 pages."), so a naive single-Extract
workflow cannot read the 7-page merged pack at all. The cheapest naive design
that can run is two uploads of <= 4 pages with the model asked directly for the
verdict (no deterministic Check block).

Splits (split_packs_2way/):
  TCxx_d1.pdf = merged pack pages 1-4 (application form p1-2, birth proof p3, income certificate p4)
  TCxx_d2.pdf = merged pack pages 5-7 (residence proof p5, category certificate p6, self-declaration p7)

Note: the older split_packs/TCxx_part1/part2.pdf are a 3+4 split (pages 1-3 and 4-7).
They are also <= 4 pages, but they do not match the 4+3 layout this workflow describes.

Workflow workflow/rte25_naive_2way_v2.json:
  d1, d2 Document -> e1 Extract (d1) -> e2 Extract (d2, after e1) -> r1 Review (after e1, e2). No Check block.
"""
import glob, hashlib, json, os, re, subprocess, sys, tempfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
OUT = "workflow/rte25_naive_2way_v2.json"
SPLIT = "split_packs_2way"
KYC = os.path.join(ROOT, "reference", "KYC-verification.json")
FLAG = "workflow/rte25_studio_v2.json"
PROMPT_LIMIT = 650
CASES6 = ["TC01", "TC07", "TC09", "TC14", "TC15", "TC20"]


def npages(p):
    return int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", p], capture_output=True, text=True).stdout).group(1))


def render(pdf, prefix):
    subprocess.run(["pdftoppm", "-r", "40", "-png", pdf, prefix], check=True)
    return sorted(glob.glob(prefix + "-*.png"))


def build_splits():
    from PIL import Image, ImageChops
    os.makedirs(SPLIT, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(1, 25):
            tc = f"TC{i:02d}"
            merged = f"merged_packs/{tc}_pack.pdf"
            assert npages(merged) == 7, tc
            for k in range(1, 8):
                subprocess.run(["pdfseparate", "-f", str(k), "-l", str(k), merged, f"{td}/{tc}_pg{k}.pdf"], check=True)
            d1, d2 = f"{SPLIT}/{tc}_d1.pdf", f"{SPLIT}/{tc}_d2.pdf"
            subprocess.run(["pdfunite", *[f"{td}/{tc}_pg{k}.pdf" for k in (1, 2, 3, 4)], d1], check=True)
            subprocess.run(["pdfunite", *[f"{td}/{tc}_pg{k}.pdf" for k in (5, 6, 7)], d2], check=True)
            full = render(merged, f"{td}/{tc}_full")
            a = render(d1, f"{td}/{tc}_d1")
            b = render(d2, f"{td}/{tc}_d2")
            def ident(x, y):
                ix, iy = Image.open(x).convert("RGB"), Image.open(y).convert("RGB")
                return ix.size == iy.size and not ImageChops.difference(ix, iy).getbbox()
            ok = len(a) == 4 and len(b) == 3 and all(ident(x, y) for x, y in zip(a, full[:4])) and all(ident(x, y) for x, y in zip(b, full[4:]))
            rows.append({"case": tc, "d1": d1, "d1_pages": npages(d1), "d2": d2, "d2_pages": npages(d2), "pages_identical_to_merged": ok})
    return rows


E1_FIELDS = [
    {"key": "verdict", "kind": "str", "hint": "RTE 25% eligibility from pages 1-4 (form, birth proof, income cert): PASS, FAIL or NEEDS_REVIEW"},
    {"key": "reason", "kind": "str", "hint": "Main reason for the verdict, one short sentence"},
    {"key": "child_name", "kind": "str", "hint": "Child name on the application form"},
    {"key": "annual_income_inr", "kind": "money", "hint": "Annual family income in rupees"},
]
E2_FIELDS = [
    {"key": "verdict", "kind": "str", "hint": "RTE 25% eligibility from pages 5-7 (residence, category cert, declaration): PASS, FAIL or NEEDS_REVIEW"},
    {"key": "reason", "kind": "str", "hint": "Main reason for the verdict, one short sentence"},
]

WF = {
    "id": "rtenaive2w",
    "name": "Baseline (naive, 2-way split) - RTE 25% verdict asked directly from Patram 1.5",
    "blocks": [
        {"id": "d1", "title": "Pack part 1: pages 1-4 (application form, birth proof, income certificate)", "type": "document",
         "expected": "", "verify": False, "onMismatch": "stop", "sample": None, "fileName": None,
         "slot": "pack_pages_1_4", "after": []},
        {"id": "d2", "title": "Pack part 2: pages 5-7 (residence proof, category certificate, self-declaration)", "type": "document",
         "expected": "", "verify": False, "onMismatch": "stop", "sample": None, "fileName": None,
         "slot": "pack_pages_5_7", "after": ["d1"]},
        {"id": "e1", "title": "Decide RTE 25% eligibility from pages 1-4", "after": ["d1"], "type": "extract",
         "doc": "d1", "pages": {"mode": "all", "list": ""}, "fields": E1_FIELDS, "when": None},
        {"id": "e2", "title": "Decide RTE 25% eligibility from pages 5-7", "after": ["d2", "e1"], "type": "extract",
         "doc": "d2", "pages": {"mode": "all", "list": ""}, "fields": E2_FIELDS, "when": None},
        {"id": "r1", "title": "Review the RTE 25% verdicts", "after": ["e1", "e2"], "type": "review",
         "instruction": "Patram 1.5 gave a verdict (PASS, FAIL or NEEDS_REVIEW) and a reason for pages 1-4 and for pages 5-7. Combine them: FAIL if either part says FAIL, otherwise NEEDS_REVIEW if either part says NEEDS_REVIEW, otherwise PASS. Then approve or correct the result.",
         "editable": True, "when": None},
    ],
    "version": 2,
}


def prompt_sizes(fields):
    return (sum(len(f["key"]) + len(f["kind"]) + len(f["hint"]) for f in fields),
            sum(len(f"- {f['key']} ({f['kind']}): {f['hint']}") + 1 for f in fields))


def validate(splits):
    probs = []
    wf = json.load(open(OUT, encoding="utf-8"))
    kyc = json.load(open(KYC, encoding="utf-8"))
    flag = json.load(open(FLAG, encoding="utf-8"))
    def keyof(w):
        keys, kinds, fk = {}, set(), set()
        for b in w["blocks"]:
            keys.setdefault(b["type"], set()).update(b)
            if b["type"] == "extract":
                for f in b["fields"]:
                    fk |= set(f); kinds.add(f["kind"])
        return set(w), keys, kinds, fk
    top, kkeys, kinds, fk = keyof(kyc)
    _, fkeys, _, _ = keyof(flag)
    if set(wf) - top: probs.append(f"top-level keys not in KYC export: {sorted(set(wf)-top)}")
    if wf.get("version") != 2: probs.append("version != 2")
    if len(wf["name"]) > 80: probs.append("name > 80 chars")
    ids = [b["id"] for b in wf["blocks"]]
    byid = {b["id"]: b for b in wf["blocks"]}
    if ids != ["d1", "d2", "e1", "e2", "r1"]: probs.append(f"unexpected ids {ids}")
    if [b["type"] for b in wf["blocks"]] != ["document", "document", "extract", "extract", "review"]: probs.append("unexpected block types/order")
    for b in wf["blocks"]:
        if b["type"] not in kkeys: probs.append(f"{b['id']}: type not in KYC export"); continue
        if set(b) - kkeys[b["type"]]: probs.append(f"{b['id']}: keys not in KYC export {sorted(set(b)-kkeys[b['type']])}")
        if set(b) - fkeys.get(b["type"], set()): probs.append(f"{b['id']}: keys not used by flagship {sorted(set(b)-fkeys[b['type']])}")
        for a in b.get("after", []):
            if a not in byid: probs.append(f"{b['id']}: after -> missing {a}")
        if b["type"] == "extract":
            if b["doc"] not in byid or byid[b["doc"]]["type"] != "document": probs.append(f"{b['id']}: bad doc")
            if b["pages"]["mode"] != "all": probs.append(f"{b['id']}: pages.mode must be all")
            for f in b["fields"]:
                if set(f) - fk: probs.append(f"{b['id']}: field keys")
                if f["kind"] not in kinds | {"num"}: probs.append(f"{b['id']}: kind {f['kind']}")
    if byid["e1"]["after"] != ["d1"]: probs.append("e1.after must be [d1]")
    if byid["e2"]["after"] != ["d2", "e1"]: probs.append("e2.after must be [d2, e1]")
    if byid["r1"]["after"] != ["e1", "e2"]: probs.append("r1.after must be [e1, e2]")
    if any(b["type"] == "check" for b in wf["blocks"]): probs.append("naive baseline must not contain a Check block")
    for e in ("e1", "e2"):
        ks = [f["key"] for f in byid[e]["fields"]]
        if "verdict" not in ks or "reason" not in ks: probs.append(f"{e} must ask verdict and reason")
    sizes = {e: prompt_sizes(byid[e]["fields"]) for e in ("e1", "e2")}
    for e, (s, _) in sizes.items():
        if s > PROMPT_LIMIT: probs.append(f"{e} prompt {s} > {PROMPT_LIMIT}")
    steps = sum(1 for b in wf["blocks"] if b["type"] in {"extract", "classify", "ask", "parse"} or (b["type"] == "document" and b.get("verify")))
    res = subprocess.run([sys.executable, "tools/validate_workflow.py", OUT], capture_output=True, text=True)
    if res.returncode: probs.append("validate_workflow.py rejected: " + res.stdout + res.stderr)
    for r in splits:
        if r["d1_pages"] > 4 or r["d2_pages"] > 4: probs.append(f"{r['case']}: a part has > 4 pages")
        if not r["pages_identical_to_merged"]: probs.append(f"{r['case']}: split pages differ from merged pack")
    info = {
        "prompt_chars": {e: {"sum_key_kind_hint": s, "rendered_list": rl} for e, (s, rl) in sizes.items()},
        "model_steps_per_run": steps, "credits_per_run": 5 * steps,
        "validate_workflow_py": res.stdout.strip(),
        "splits_checked": len(splits),
        "all_parts_le_4_pages": all(r["d1_pages"] <= 4 and r["d2_pages"] <= 4 for r in splits),
        "all_split_pages_identical_to_merged": all(r["pages_identical_to_merged"] for r in splits),
    }
    return probs, info


def main():
    splits = build_splits()
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(WF, fh, ensure_ascii=False, indent=2); fh.write("\n")
    print("Existing split_packs (3+4) page counts for the 6 stratified cases:")
    for tc in CASES6:
        print(f"  {tc}: part1={npages(f'split_packs/{tc}_part1.pdf')} pages (merged 1-3), part2={npages(f'split_packs/{tc}_part2.pdf')} pages (merged 4-7)")
    print("New split_packs_2way (4+3):")
    for r in splits:
        mark = " *" if r["case"] in CASES6 else ""
        print(f"  {r['case']}{mark}: {r['d1']} {r['d1_pages']}p | {r['d2']} {r['d2_pages']}p | identical_to_merged={r['pages_identical_to_merged']}")
    probs, info = validate(splits)
    print(f"wrote {OUT}")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    print("VALIDATION:", "OK" if not probs else "PROBLEMS")
    for p in probs: print("  -", p)
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
