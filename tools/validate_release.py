#!/usr/bin/env python3
"""Validate the Studio v2 workflows shipped in this repository (release version).

Checks, for workflow/rte25_studio_v2.json, workflow/rte25_naive_2way_v2.json and
workflow/rte25_naive_baseline_v2.json:
  1. only block types / keys / rule ops / when ops / field kinds / calc functions
     that appear in the Playground export reference/KYC-verification.json
  2. the Playground import rules mirrored by tools/validate_workflow.py
  3. page counts of the shipped sample packs (<= 4 pages per Extract input)
  4. credits per run (5 credits per model step)
The full offline suite (merged-pack pixel checks, ground-truth dry run) lives in the
development workspace; this release keeps the repository small.
"""
import glob, json, os, re, subprocess, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
KYC = os.path.join(ROOT, "reference", "KYC-verification.json")
WFS = ["rte25_studio_v2.json", "rte25_naive_2way_v2.json", "rte25_naive_baseline_v2.json"]
problems = []
def bad(m): problems.append(m)

kyc = json.load(open(KYC, encoding="utf-8"))
top_keys, blk_keys = set(kyc), {}
rule_keys, field_keys, ops, when_ops, kinds, page_modes, sev = set(), set(), set(), set(), set(), set(), set()
for b in kyc["blocks"]:
    blk_keys.setdefault(b["type"], set()).update(b)
    if b["type"] == "extract":
        for f in b["fields"]:
            field_keys |= set(f); kinds.add(f["kind"])
        page_modes.add(b["pages"]["mode"])
    if b["type"] == "check":
        for r in b["rules"]:
            rule_keys |= set(r); ops.add(r["op"]); sev.add(r["severity"])
    w = b.get("when")
    if w:
        for it in w.get("items", [w]):
            if "op" in it: when_ops.add(it["op"])
calc_funcs = {"if", "has", "mid", "lastword"}

def check_when(w, where):
    if not w: return
    if set(w) - {"block", "field", "op", "value", "mode", "items"}: bad(f"{where}: when keys not in KYC export")
    if "op" in w and w["op"] not in when_ops: bad(f"{where}: when op {w['op']} not in KYC export")
    for it in w.get("items", []): check_when(it, where)

for name in WFS:
    path = os.path.join(ROOT, "workflow", name)
    wf = json.load(open(path, encoding="utf-8"))
    if wf.get("version") != 2: bad(f"{name}: version != 2")
    if set(wf) - top_keys: bad(f"{name}: top-level keys not in KYC export: {sorted(set(wf)-top_keys)}")
    if len(str(wf.get("name", ""))) > 80: bad(f"{name}: name > 80 chars")
    ids = [b["id"] for b in wf["blocks"]]
    if len(ids) != len(set(ids)): bad(f"{name}: duplicate ids")
    prompts = {}
    for b in wf["blocks"]:
        t = b["type"]
        if t not in blk_keys: bad(f"{name}: block type {t}"); continue
        if set(b) - blk_keys[t]: bad(f"{name}/{b['id']}: keys not in KYC export: {sorted(set(b)-blk_keys[t])}")
        for a in b.get("after", []):
            if a not in ids: bad(f"{name}/{b['id']}: after -> missing {a}")
        check_when(b.get("when"), f"{name}/{b['id']}")
        if t == "extract":
            if b["pages"]["mode"] not in page_modes | {"choose"}: bad(f"{name}/{b['id']}: pages.mode")
            prompts[b["id"]] = sum(len(f["key"]) + len(f["kind"]) + len(f["hint"]) for f in b["fields"])
            for f in b["fields"]:
                if set(f) - field_keys or f["kind"] not in kinds | {"num"}: bad(f"{name}/{b['id']}: field schema")
            if prompts[b["id"]] > 650: bad(f"{name}/{b['id']}: prompt {prompts[b['id']]} > 650 chars")
        if t == "check":
            for r in b["rules"]:
                if set(r) - rule_keys or r["op"] not in ops or r["severity"] not in sev: bad(f"{name}/{b['id']}: rule schema {r.get('id')}")
                for fn in re.findall(r"([A-Za-z_]\w*)\s*\(", r.get("calc", "")):
                    if fn not in calc_funcs: bad(f"{name}: calc function {fn}()")
    res = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "validate_workflow.py"), path], capture_output=True, text=True)
    steps = sum(1 for b in wf["blocks"] if b["type"] in {"extract", "classify", "ask", "parse"} or (b["type"] == "document" and b.get("verify")))
    print(f"{name}: {len(wf['blocks'])} blocks · {steps} model step(s) = {5*steps} credits/run · extract prompt chars {prompts} · import rules: {'OK' if res.returncode == 0 else 'PROBLEMS'}")
    if res.returncode: bad(f"validate_workflow.py rejected {name}: {res.stdout}")

def npages(p):
    return int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", p], capture_output=True, text=True).stdout).group(1))

print("\nSample packs (each part must be <= 4 pages):")
for p in sorted(glob.glob(os.path.join(ROOT, "split_packs_3way", "*.pdf")) + glob.glob(os.path.join(ROOT, "split_packs_2way", "*.pdf"))):
    n = npages(p)
    print(f"  {os.path.relpath(p, ROOT)}: {n} pages")
    if n > 4: bad(f"{p}: {n} pages > 4")

print("\nRESULT:", "ALL CHECKS PASSED" if not problems else "PROBLEMS")
for p in problems: print("  -", p)
sys.exit(1 if problems else 0)
