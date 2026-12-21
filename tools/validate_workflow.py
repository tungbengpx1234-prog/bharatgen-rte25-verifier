#!/usr/bin/env python3
"""Offline validator that mirrors the BharatGen Playground workflow import checks
(reverse-engineered from the public front-end bundle, see SPEC.md §4.2) plus
reference checks the builder applies (field refs, doc refs, formula refs)."""
import json, sys, re

TYPES = {"document", "ask", "followup", "parse", "extract", "classify", "split", "section", "check", "review", "foreach", "subflow"}
KINDS = {"str", "num", "money", "date", "code", "bool"}
OPS = {"present", "equals", "not_equals", "contains", "at_least", "at_most", "between", "valid", "same_as", "name_match",
       "sum_of", "age_at_least", "age_at_most", "before", "after", "within_days", "group"}
WHEN_OPS = {"contains", "not_contains", "equals", "not_equals", "present", "missing", "at_least", "at_most"}
MODEL_BLOCKS = {"ask", "followup", "parse", "extract", "classify", "split", "section"}
KEY = lambda s: re.sub(r"^_+|_+$", "", re.sub(r"[^a-z0-9]+", "_", s.lower()))[:40]

def refs_of(b):
    t = b["type"]; out = []
    if t == "extract":
        out += [f"{b['id']}.{KEY(f[0] if isinstance(f, list) else f['key'])}" for f in b.get("fields", [])]
        for tb in b.get("tables", []) or []:
            for col in tb.get("columns", []):
                ck = col[0] if isinstance(col, list) else col.get("key")
                out.append(f"{b['id']}.{KEY(tb['key'])}[*].{KEY(ck)}")
    elif t == "classify":
        out.append(f"{b['id']}.label")
    elif t == "document" and b.get("verify"):
        out.append(f"{b['id']}.document_type")
    elif t == "review":
        out.append(f"{b['id']}.outcome")
    elif t == "check":
        def walk(rs):
            for r in rs:
                if r.get("op") == "group": walk(r.get("items", []))
                elif r.get("calc") and r.get("key"): out.append(f"{b['id']}.{r['key']}")
        walk(b.get("rules", []))
    elif t == "split":
        out += [f"{b['id']}.documents", f"{b['id']}.items[*].type"]
    return out

def ancestors(blocks, bid):
    byid = {b["id"]: b for b in blocks}
    seen, stack = set(), list(byid[bid].get("after", []))
    while stack:
        x = stack.pop()
        if x in seen or x not in byid: continue
        seen.add(x); stack += byid[x].get("after", [])
    return seen

def validate(wf):
    probs = []
    if not isinstance(wf, dict): return ["workflow is not an object"]
    if not isinstance(wf.get("blocks"), list): return ["no blocks list"]
    if isinstance(wf.get("version"), (int, float)) and wf["version"] > 2: probs.append("later version")
    if not wf["blocks"]: probs.append("empty")
    if len(wf["blocks"]) > 60: probs.append("more than 60 blocks")
    if len(str(wf.get("name", ""))) > 80: probs.append("name longer than 80")
    ids = [b.get("id") for b in wf["blocks"]]
    if len(ids) != len(set(ids)): probs.append("duplicate ids")
    byid = {b["id"]: b for b in wf["blocks"]}
    for i, b in enumerate(wf["blocks"]):
        if b.get("type") not in TYPES: probs.append(f"block {i+1}: bad type {b.get('type')}")
        if not isinstance(b.get("id"), str) or not b["id"]: probs.append(f"block {i+1}: no id")
        for a in b.get("after", []) or []:
            if a == b["id"]: probs.append(f"{b['id']} waits for itself")
            elif a not in byid: probs.append(f"{b['id']} waits for missing {a}")
    # cycles
    color = {}
    def dfs(u, path):
        color[u] = 1
        for a in byid[u].get("after", []) or []:
            if a not in byid: continue
            if color.get(a) == 1: probs.append("cycle: " + " -> ".join(path + [u, a])); return
            if not color.get(a): dfs(a, path + [u])
        color[u] = 2
    for u in byid:
        if not color.get(u): dfs(u, [])
    docs = {b["id"] for b in wf["blocks"] if b["type"] == "document"}
    for b in wf["blocks"]:
        t = b["type"]
        if t in MODEL_BLOCKS or t in ("ask",):
            if b.get("doc") not in docs and b.get("doc") not in byid: probs.append(f"{b['id']}: doc {b.get('doc')} not found")
        if t == "extract":
            for f in b.get("fields", []):
                k = f[1] if isinstance(f, list) else f.get("kind")
                if k not in KINDS: probs.append(f"{b['id']}: bad kind {k}")
            if not b.get("fields") and not b.get("tables"): probs.append(f"{b['id']}: no fields")
        if t == "check":
            anc = ancestors(wf["blocks"], b["id"]) | {b["id"]}
            avail = set()
            for a in anc: avail |= set(refs_of(byid[a]))
            norm = lambda r: re.sub(r"\[(?:\d+|[^\][=]+=[^\]]*)\]", "[*]", r)
            availn = {norm(x) for x in avail}
            def chk(rules):
                for r in rules:
                    if r.get("op", "present") not in OPS: probs.append(f"{b['id']}: bad op {r.get('op')}")
                    if r.get("op") == "group": chk(r.get("items", [])); continue
                    if r.get("calc"):
                        for ref in re.findall(r"[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z0-9_.\[\]*=]+", r["calc"]):
                            if norm(ref) not in availn: probs.append(f"{b['id']}: formula uses {ref}, not read before it")
                    else:
                        if not r.get("field"): probs.append(f"{b['id']}: rule without field")
                        elif norm(r["field"]) not in availn: probs.append(f"{b['id']}: field {r['field']} not read before it")
                    if r.get("op") in ("same_as",) or (r.get("op") == "name_match" and not str(r.get("value", "")).strip()):
                        if not r.get("other") or norm(r["other"]) not in availn:
                            probs.append(f"{b['id']}: {r.get('op')} needs second field ({r.get('other')})")
                    if r.get("severity", "fail") not in ("fail", "flag"): probs.append(f"{b['id']}: bad severity")
            chk(b.get("rules", []))
        w = b.get("when")
        def chw(w):
            if not w: return
            for it in w.get("items", []) or []: chw(it)
            if w.get("block") and w["block"] not in byid: probs.append(f"{b['id']}: when refers to missing {w['block']}")
            if w.get("op") and w["op"] not in WHEN_OPS: probs.append(f"{b['id']}: when op {w['op']} unknown")
        chw(w)
    return probs

if __name__ == "__main__":
    ok = True
    for p in sys.argv[1:]:
        wf = json.load(open(p, encoding="utf-8"))
        pr = validate(wf)
        n_model = sum(1 for b in wf["blocks"] if b["type"] in MODEL_BLOCKS or (b["type"] == "document" and b.get("verify")))
        print(f"{p}: {'OK' if not pr else 'PROBLEMS'} · {len(wf['blocks'])} blocks · ~{n_model} model calls (+verify) ")
        for x in pr: print("   -", x); ok = False
    sys.exit(0 if ok else 1)
