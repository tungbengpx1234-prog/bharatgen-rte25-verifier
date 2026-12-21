"""Build the 3-document / 3-extract Studio v2 flagship, the 2-document naive baseline,
and the 3-way split packs (pages 1-2, 3-4, 5-7)."""
import json, os, re, shutil, subprocess, tempfile, copy
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
SRC = "workflow/rte25_studio_v2.two_doc.bak.json"
if not os.path.exists(SRC):
    shutil.copy("workflow/rte25_studio_v2.json", SRC)
NSRC = "workflow/naive_studio_v2.one_doc.bak.json"
if not os.path.exists(NSRC):
    shutil.copy("workflow/naive_studio_v2.json", NSRC)

def npages(p):
    out = subprocess.run(["pdfinfo", p], capture_output=True, text=True).stdout
    return int([l for l in out.splitlines() if l.startswith("Pages:")][0].split()[1])

os.makedirs("split_packs_3way", exist_ok=True)
for i in range(1, 25):
    tc = f"TC{i:02d}"
    src = f"merged_packs/{tc}_pack.pdf"
    assert npages(src) == 7
    td = tempfile.mkdtemp()
    subprocess.run(["pdfseparate", src, f"{td}/p%d.pdf"], check=True)
    P = lambda n: f"{td}/p{n}.pdf"
    subprocess.run(["pdfunite", P(1), P(2), f"split_packs_3way/{tc}_p1.pdf"], check=True)
    subprocess.run(["pdfunite", P(3), P(4), f"split_packs_3way/{tc}_p2.pdf"], check=True)
    subprocess.run(["pdfunite", P(5), P(6), P(7), f"split_packs_3way/{tc}_p3.pdf"], check=True)
    shutil.rmtree(td)
    assert [npages(f"split_packs_3way/{tc}_p{k}.pdf") for k in (1, 2, 3)] == [2, 2, 3], tc

old = json.load(open(SRC))
B = {b["id"]: b for b in old["blocks"]}
assert "d3" not in B, "source is not the two-document version"
f1 = {f["key"]: f for f in B["e1"]["fields"]}
f2 = {f["key"]: f for f in B["e2"]["fields"]}

app_keys = ["application_no", "application_date", "state", "child_name", "dob", "father_name", "mother_name",
            "category_claimed", "annual_income", "residence_ward", "school_ward", "distance_km", "form_signed"]
birth_keys = ["birth_kind", "birth_child_name", "birth_dob", "birth_father_name", "birth_legible"]
income_keys = ["income_kind", "income_holder_name", "income_child_name", "income_annual", "income_issue_date",
               "income_valid_until", "income_signed", "income_sealed", "income_legible", "income_stamp_over_text", "income_handwritten"]
rest_keys = ["residence_kind", "residence_holder_name", "residence_proof_ward", "residence_legible", "category_kind",
             "category_value", "category_child_name", "declaration_kind", "declaration_parent_name", "declaration_child_name",
             "declaration_child_dob", "declaration_signed", "pack_pages_complete", "alteration_signs"]
allf = {**f1, **f2}
assert set(allf) == set(app_keys + birth_keys + income_keys + rest_keys)

hints = {
    "birth_kind": "Page 1: birth cert or other?",
    "income_kind": "Page 2: what is it?",
    "residence_kind": "Page 1 title: Electricity Bill/Ration Card/Domicile Cert; 'not submitted' if NOT SUBMITTED",
    "category_kind": "Page 2: caste/category cert or NOT APPLICABLE?",
    "category_value": "Page 2 Category: SC/ST/OBC; N/A if NOT APPLICABLE",
    "income_stamp_over_text": "true only if stamp covers table; seal on signature=false",
    "income_legible": "false if skewed/faded/noisy/cropped",
    "birth_child_name": "Birth: child name",
    "birth_dob": "Birth: DOB",
    "income_handwritten": "Are the income amount or dates handwritten?",
    "declaration_kind": "Page 3: what is it?",
    "pack_pages_complete": "All 3 pages present?",
}
def flds(keys):
    out = []
    for k in keys:
        f = copy.deepcopy(allf[k])
        if k in hints: f["hint"] = hints[k]
        assert len(f["hint"]) <= 90, k
        out.append(f)
    return out

doc_t = B["d1"]
def doc(id_, title, expected, slot, after):
    d = copy.deepcopy(doc_t)
    d.update(id=id_, title=title, expected=expected, verify=False, slot=slot, after=after)
    return d
ext_t = B["e1"]
def ext(id_, title, d, keys):
    e = copy.deepcopy(ext_t)
    e.update(id=id_, title=title, after=[d], doc=d, pages={"mode": "all", "list": ""}, fields=flds(keys), when=None)
    return e

owner = {}
for k in app_keys: owner[k] = "e1"
for k in birth_keys + income_keys: owner[k] = "e2"
for k in rest_keys: owner[k] = "e3"

c1 = copy.deepcopy(B["c1"])
def remap(s):
    if not isinstance(s, str): return s
    return re.sub(r"\be[12]\.([A-Za-z_]\w*)", lambda m: owner[m.group(1)] + "." + m.group(1), s)
for r in c1["rules"]:
    for k in ("field", "other", "calc"):
        if k in r: r[k] = remap(r[k])
c1["after"] = ["e1", "e2", "e3"]

# Calibration after the live 3-case pilot: residence_kind came back "not read" on present proofs.
# R03 (and the route figures that repeat it) also accept a proof whose kind is "not read" but whose
# ward was read. A "DOCUMENT NOT SUBMITTED" / "missing" page 1 still fails, whatever the ward says.
R03_OLD = 'has(e3.residence_kind, "bill", "ration", "domicile", "residence", "rent", "electricity", "address")'
R03_NEW = '(has(e3.residence_kind, "bill", "ration", "domicile", "residence", "rent", "electricity", "address", "voter", "aadhaar", "passport", "licen") || (has(e3.residence_kind, "not read") && has(e3.residence_proof_ward, "ward 0", "ward 1", "ward 2", "ward 3", "ward 4", "ward 5", "ward 6", "ward 7", "ward 8", "ward 9")))'
n_r03 = 0
for r in c1["rules"]:
    if "calc" in r and R03_OLD in r["calc"]:
        r["calc"] = r["calc"].replace(R03_OLD, R03_NEW); n_r03 += 1
assert n_r03 == 4, n_r03

blocks = [
    doc("d1", "Application form (2 pages)", "RTE 25% admission application form, 2 pages", "application_form", []),
    doc("d2", "Birth proof and income certificate (2 pages)", "Birth proof followed by the income certificate", "birth_and_income", ["d1"]),
    doc("d3", "Residence proof, category certificate and self-declaration (3 pages)", "Residence proof, category certificate, self-declaration", "residence_category_decl", ["d2"]),
    ext("e1", "Read the application form", "d1", app_keys),
    ext("e2", "Read the birth proof and income certificate", "d2", birth_keys + income_keys),
    ext("e3", "Read residence, category and self-declaration", "d3", rest_keys),
    c1, copy.deepcopy(B["r_pass"]), copy.deepcopy(B["r_fail"]), copy.deepcopy(B["r_review"]),
]
# Batch 1 live runs: parallel extracts fired 2 concurrent /ask calls (502 on 4 of 8 runs), and
# "Re-run from here" on e1/e2 skipped the parallel e3. Chain the extracts so one /ask runs at a time
# and a re-run of e1 or e2 continues through every later extract before c1.
for b in blocks:
    if b["id"] == "e2": b["after"] = ["d2", "e1"]
    if b["id"] == "e3": b["after"] = ["d3", "e2"]

new = copy.deepcopy(old)
new["blocks"] = blocks
new["name"] = "RTE 25% Admission Pack Verifier (Studio v2, three document parts)"
json.dump(new, open("workflow/rte25_studio_v2.json", "w"), indent=2, ensure_ascii=False)

# naive: two documents, two extracts
nv = json.load(open(NSRC))
N = {b["id"]: b for b in nv["blocks"]}
nd1 = copy.deepcopy(N["d1"]); nd1.update(title="Application form (2 pages)", slot="application_form", after=[])
nd2 = copy.deepcopy(N["d1"]); nd2.update(id="d2", title="Birth proof and income certificate (2 pages)", slot="birth_and_income", after=["d1"])
ne1 = copy.deepcopy(N["e1"]); ne1.update(title="Read the application form", doc="d1", after=["d1"], fields=[
    {"key": "child_name", "kind": "str", "hint": "Name of the child"},
    {"key": "annual_income", "kind": "money", "hint": "Family income on the form"}])
ne2 = copy.deepcopy(N["e1"]); ne2.update(id="e2", title="Read birth proof and income certificate", doc="d2", after=["d2"], fields=[
    {"key": "birth_kind", "kind": "str", "hint": "Page 1: what it is, e.g. birth certificate"},
    {"key": "income_kind", "kind": "str", "hint": "Page 2: what it is, e.g. income certificate"},
    {"key": "income_annual", "kind": "money", "hint": "Page 2: annual income, number"}])
nc1 = copy.deepcopy(N["c1"]); nc1["after"] = ["e1", "e2"]
for r in nc1["rules"]:
    for k in ("field", "other", "calc"):
        if k in r and isinstance(r[k], str):
            r[k] = r[k].replace("e1.birth_kind", "e2.birth_kind").replace("e1.income_kind", "e2.income_kind").replace("e1.annual_income", "e2.income_annual")
nn = copy.deepcopy(nv)
nn["blocks"] = [nd1, nd2, ne1, ne2, nc1]
nn["name"] = "Baseline (naive) - RTE 25% presence and income check (two small documents)"
json.dump(nn, open("workflow/naive_studio_v2.json", "w"), indent=2, ensure_ascii=False)
print("built")
