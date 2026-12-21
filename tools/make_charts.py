#!/usr/bin/env python3
"""Publication-grade charts (300 DPI) for the RTE 25% flagship, from live_runs/rte25_v3/evaluation_summary.json.

Outputs (deliverables/charts/):
  confusion_matrix_live_24.png
  safety_metrics_live_24.png
  architecture_diagram.png
"""
import json, os, textwrap
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
OUT = "charts"
os.makedirs(OUT, exist_ok=True)
S = 3  # 100 px per inch at design scale -> 300 DPI
DPI = (300, 300)

INTER = "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf"
FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def font(size, weight="Regular"):
    try:
        f = ImageFont.truetype(INTER, int(size * S))
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
        return f
    except Exception:
        return ImageFont.truetype(FALLBACK, int(size * S))

INK = "#111827"; MUTED = "#4B5563"; GRID = "#E5E7EB"; WHITE = "#FFFFFF"
GREEN = "#15803D"; GREEN_BG = "#DCFCE7"; RED = "#B91C1C"; AMBER = "#B45309"; BLUE = "#1D4ED8"

def text(d, xy, s, f, fill=INK, anchor="la"):
    d.text((xy[0] * S, xy[1] * S), s, font=f, fill=fill, anchor=anchor)

def rect(d, box, fill=None, outline=None, width=1, radius=0):
    b = [v * S for v in box]
    if radius:
        d.rounded_rectangle(b, radius=radius * S, fill=fill, outline=outline, width=int(width * S))
    else:
        d.rectangle(b, fill=fill, outline=outline, width=int(width * S))

def twidth(d, s, f):
    return d.textlength(s, font=f) / S

ev = json.load(open("live_runs/rte25_v3/evaluation_summary.json", encoding="utf-8"))
prim = ev["primary_verdict_routed_branch"]
sec = ev["secondary_verdict_check_decision"]
safe = ev["safety_routed_branch"]
LABELS = ["PASS", "FAIL", "NEEDS_REVIEW"]

# ------------------------------------------------------------------ 1. confusion matrix
def confusion():
    W, H = 1100, 1110
    img = Image.new("RGB", (W * S, H * S), WHITE); d = ImageDraw.Draw(img)
    text(d, (60, 40), "RTE 25% flagship — 24/24 live BharatGen Playground runs", font(30, "Bold"))
    text(d, (60, 86), "Confusion matrix · verdict = executed Review branch (r_pass / r_fail / r_review)", font(19), MUTED)
    acc = prim["accuracy"]
    text(d, (60, 128), f"Accuracy {acc['correct']}/{acc['of']} = {acc['pct']}    ·    Macro-F1 {prim['macro_f1']:.4f}", font(22, "SemiBold"), BLUE)

    cm = prim["confusion_matrix_rows_truth_cols_pred"]
    x0, y0, cell = 300, 250, 200
    # column headers
    text(d, (x0 + 1.5 * cell, y0 - 78), "Predicted verdict (executed Review branch)", font(18, "SemiBold"), MUTED, "mm")
    for j, p in enumerate(LABELS):
        text(d, (x0 + (j + 0.5) * cell, y0 - 32), p, font(20, "SemiBold"), INK, "mm")
    # row headers
    lab = Image.new("RGBA", (260 * S, 40 * S), (0, 0, 0, 0)); ld = ImageDraw.Draw(lab)
    ld.text((130 * S, 20 * S), "Ground truth", font=font(18, "SemiBold"), fill=MUTED, anchor="mm")
    lab = lab.rotate(90, expand=True)
    img.paste(lab, (int(150 * S), int((y0 + 1.5 * cell) * S - lab.height / 2)), lab)
    for i, g in enumerate(LABELS):
        text(d, (x0 - 24, y0 + (i + 0.5) * cell), g, font(20, "SemiBold"), INK, "rm")

    blues = ["#EFF6FF", "#DBEAFE", "#BFDBFE", "#93C5FD", "#60A5FA", "#3B82F6", "#2563EB"]
    for i, g in enumerate(LABELS):
        for j, p in enumerate(LABELS):
            v = cm[g][p]
            x, y = x0 + j * cell, y0 + i * cell
            if i == j:
                shade = blues[min(6, 1 + v)] if v else "#F8FAFC"
                fg = WHITE if v >= 5 else INK
            else:
                shade = "#FEE2E2" if v else "#F8FAFC"
                fg = RED if v else "#9CA3AF"
            rect(d, (x + 3, y + 3, x + cell - 3, y + cell - 3), fill=shade, radius=10)
            text(d, (x + cell / 2, y + cell / 2 - 12), str(v), font(52, "Bold"), fg, "mm")
            tag = "correct" if i == j else ("error" if v else "")
            if tag:
                text(d, (x + cell / 2, y + cell / 2 + 44), tag, font(16, "Medium"), fg if v else "#9CA3AF", "mm")
    # totals per row on the right
    tx = x0 + 3 * cell + 40
    text(d, (tx, y0 - 32), "Recall", font(18, "SemiBold"), MUTED, "lm")
    for i, g in enumerate(LABELS):
        pc = prim["per_class"][g]
        text(d, (tx, y0 + (i + 0.5) * cell - 12), f"{pc['recall']*100:.1f}%", font(24, "Bold"), INK, "lm")
        text(d, (tx, y0 + (i + 0.5) * cell + 18), f"{pc['tp']}/{pc['support']}", font(16), MUTED, "lm")
    # precision under columns
    py = y0 + 3 * cell + 30
    text(d, (x0 - 24, py + 14), "Precision", font(18, "SemiBold"), MUTED, "rm")
    for j, p in enumerate(LABELS):
        pc = prim["per_class"][p]
        text(d, (x0 + (j + 0.5) * cell, py + 14), f"{pc['precision']*100:.1f}%  ({pc['tp']}/{pc['tp']+pc['fp']})", font(20, "SemiBold"), INK, "mm")

    # error callouts + footnote
    fy = py + 64
    rect(d, (60, fy, W - 60, fy + 146), fill="#F9FAFB", outline=GRID, width=1.5, radius=12)
    errs = "TC22  NEEDS_REVIEW → PASS      ·      TC24  NEEDS_REVIEW → PASS      ·      TC23  NEEDS_REVIEW → FAIL"
    text(d, (84, fy + 26), "3 errors, all on NEEDS_REVIEW cases:", font(17, "SemiBold"), INK, "lm")
    text(d, (W / 2, fy + 54), errs, font(17, "Medium"), RED, "mm")
    sa = sec["accuracy"]
    foot = (f"Footnote: the Check block's own decision summary reads {sa['correct']}/{sa['of']} = {sa['pct']} (macro-F1 {sec['macro_f1']:.4f}). "
            "It differs only on TC11, where the summary says \"Marked for human review\" but the executed branch is r_fail (FAIL), "
            "which matches the expected FAIL. No hard-ineligible FAIL case was approved; no eligible PASS case was rejected.")
    lines = textwrap.wrap(foot, 118)
    for k, ln in enumerate(lines):
        text(d, (84, fy + 84 + k * 24), ln, font(15), MUTED, "lm")
    img.save(f"{OUT}/confusion_matrix_live_24.png", dpi=DPI)
    return img

# ------------------------------------------------------------------ 2. safety metrics
def safety():
    W, H = 1300, 800
    img = Image.new("RGB", (W * S, H * S), WHITE); d = ImageDraw.Draw(img)
    text(d, (60, 40), "Public-sector safety profile — 24/24 live BharatGen Playground runs", font(30, "Bold"))
    text(d, (60, 86), "RTE 25% flagship · verdict = executed Review branch · higher is better for rates, lower is better for error rates", font(19), MUTED)

    fa_hard = safe["false_auto_approval_hard_FAIL_to_PASS"]
    fa_all = safe["false_auto_approval_non_pass_to_PASS"]
    fr = safe["false_rejection_PASS_to_FAIL_or_REVIEW"]
    rows = [
        ("Eligible-child approval recall", "Eligible PASS cases routed to PASS", 6, 6, "good"),
        ("Hard-ineligible catch rate", "Hard FAIL cases not auto-approved", 12 - fa_hard["count"], 12, "good"),
        ("False rejection rate", "Eligible PASS cases routed to FAIL / NEEDS_REVIEW", fr["count"], fr["of"], "error"),
        ("Hard-FAIL false auto-approval", "Hard FAIL cases routed to PASS", fa_hard["count"], fa_hard["of"], "error"),
        ("Overall non-PASS false auto-approval", "Non-PASS cases routed to PASS (" + ", ".join(fa_all["cases"]) + ")", fa_all["count"], fa_all["of"], "warn"),
    ]
    x0, x1 = 520, 1110
    y = 170
    bh = 54
    gap = 62
    # axis gridlines
    top = y - 20; bot = y + len(rows) * (bh + gap) - gap + 20
    for pct in (0, 25, 50, 75, 100):
        gx = x0 + (x1 - x0) * pct / 100
        d.line([(gx * S, top * S), (gx * S, bot * S)], fill=GRID, width=int(1.5 * S))
        text(d, (gx, bot + 22), f"{pct}%", font(15), MUTED, "mm")
    colors = {"good": "#16A34A", "error": "#DC2626", "warn": "#F59E0B"}
    for k, (name, sub, num, den, kind) in enumerate(rows):
        yy = y + k * (bh + gap)
        rate = num / den
        text(d, (60, yy + bh / 2 - 14), name, font(21, "SemiBold"), INK, "lm")
        text(d, (60, yy + bh / 2 + 16), sub, font(16), MUTED, "lm")
        rect(d, (x0, yy, x1, yy + bh), fill="#F3F4F6", radius=8)
        if rate > 0:
            w = max((x1 - x0) * rate, 10)
            rect(d, (x0, yy, x0 + w, yy + bh), fill=colors[kind], radius=8)
        pct = rate * 100
        lab = f"{num}/{den} = {pct:.0f}%" if abs(pct - round(pct)) < 0.05 else f"{num}/{den} = {pct:.1f}%"
        text(d, (x1 + 20, yy + bh / 2), lab, font(22, "Bold"), INK if kind != "good" else GREEN, "lm")
    # legend
    ly = bot + 62
    items = [("Higher is better", colors["good"]), ("Error rate (lower is better)", colors["error"]), ("Residual risk: review cases auto-approved", colors["warn"])]
    lx = 60
    for lab_, col in items:
        rect(d, (lx, ly - 10, lx + 22, ly + 12), fill=col, radius=4)
        text(d, (lx + 32, ly + 1), lab_, font(16, "Medium"), INK, "lm")
        lx += 32 + twidth(d, lab_, font(16, "Medium")) + 44
    img.save(f"{OUT}/safety_metrics_live_24.png", dpi=DPI)
    return img

# ------------------------------------------------------------------ 3. architecture
def arrow(d, p, q, color="#374151", width=3, head=12):
    d.line([(p[0] * S, p[1] * S), (q[0] * S, q[1] * S)], fill=color, width=int(width * S))
    import math
    ang = math.atan2(q[1] - p[1], q[0] - p[0])
    a1 = ang + math.radians(150); a2 = ang - math.radians(150)
    pts = [(q[0] * S, q[1] * S), ((q[0] + head * math.cos(a1)) * S, (q[1] + head * math.sin(a1)) * S),
           ((q[0] + head * math.cos(a2)) * S, (q[1] + head * math.sin(a2)) * S)]
    d.polygon(pts, fill=color)

def box(d, b, title, lines, fill, border, tcol=INK, tsize=19, lsize=15):
    rect(d, b, fill=fill, outline=border, width=2.5, radius=14)
    cx = (b[0] + b[2]) / 2
    n = len(lines)
    total = 30 + n * 22
    ty = (b[1] + b[3]) / 2 - total / 2 + 14
    text(d, (cx, ty), title, font(tsize, "Bold"), tcol, "mm")
    for k, ln in enumerate(lines):
        text(d, (cx, ty + 30 + k * 22), ln, font(lsize), MUTED, "mm")

def architecture():
    W, H = 1600, 900
    img = Image.new("RGB", (W * S, H * S), WHITE); d = ImageDraw.Draw(img)
    text(d, (60, 40), "Track 1 · No-Code Studio v2 workflow — RTE 25% Admission Pack Verifier", font(30, "Bold"))
    text(d, (60, 86), "3-way document split → sequential Patram 1.5 extraction → deterministic 34-rule check → 3-branch conditional human review", font(19), MUTED)

    # column 1: split
    box(d, (50, 330, 290, 500), "7-page RTE pack", ["application p1–2 · birth p3", "income p4 · residence p5", "category p6 · declaration p7"], "#F3F4F6", "#9CA3AF")
    text(d, (170, 300), "Input", font(17, "SemiBold"), MUTED, "mm")
    parts = [
        ((360, 170, 650, 290), "d1 · Document (2 pages)", ["pages 1–2 · application form"]),
        ((360, 355, 650, 475), "d2 · Document (2 pages)", ["pages 3–4 · birth proof + income"]),
        ((360, 540, 650, 660), "d3 · Document (3 pages)", ["pages 5–7 · residence, category,", "self-declaration"]),
    ]
    text(d, (505, 135), "3-Way Split (2 + 2 + 3 pages)", font(18, "SemiBold"), BLUE, "mm")
    for b, t, l in parts:
        box(d, b, t, l, "#EFF6FF", "#3B82F6")
    # connectors input -> parts
    d.line([(290 * S, 415 * S), (325 * S, 415 * S)], fill="#374151", width=3 * S)
    d.line([(325 * S, 230 * S), (325 * S, 600 * S)], fill="#374151", width=3 * S)
    for yy in (230, 415, 600):
        arrow(d, (325, yy), (358, yy))

    # column 2: extracts
    ex = [
        ((720, 170, 1010, 290), "e1 · Extract · Patram 1.5", ["application form · 13 fields", "5 credits"]),
        ((720, 355, 1010, 475), "e2 · Extract · Patram 1.5", ["birth proof + income · 16 fields", "5 credits"]),
        ((720, 540, 1010, 660), "e3 · Extract · Patram 1.5", ["residence, category, declaration", "14 fields · 5 credits"]),
    ]
    text(d, (865, 135), "Sequential Extract · Patram 1.5", font(18, "SemiBold"), "#6D28D9", "mm")
    text(d, (865, 690), "e1 → e2 → e3 · 3 × 5 = 15 credits", font(14, "Medium"), "#6D28D9", "mm")
    for b, t, l in ex:
        box(d, b, t, l, "#F5F3FF", "#8B5CF6")
    for yy in (230, 415, 600):
        arrow(d, (650, yy), (718, yy))
    # sequential chain e1 -> e2 -> e3 (dashed look via short segments on the right side)
    for (ya, yb) in ((290, 355), (475, 540)):
        arrow(d, (865, ya), (865, yb - 2), color="#8B5CF6", width=2.5, head=10)

    # column 3: check
    text(d, (1175, 135), "Deterministic Check", font(18, "SemiBold"), "#0F766E", "mm")
    box(d, (1060, 300, 1290, 530), "c1 · Check block", ["34 rules, 0 credits", "R01–R20 hard rules", "Q03–Q13 quality /", "integrity flags", "route_pass · route_fail", "route_review"], "#F0FDFA", "#14B8A6", lsize=15)
    # extracts -> check
    for yy in (230, 600):
        d.line([(1010 * S, yy * S), (1035 * S, yy * S)], fill="#374151", width=3 * S)
    d.line([(1010 * S, 415 * S), (1035 * S, 415 * S)], fill="#374151", width=3 * S)
    d.line([(1035 * S, 230 * S), (1035 * S, 600 * S)], fill="#374151", width=3 * S)
    arrow(d, (1035, 415), (1058, 415))

    # column 4: reviews
    text(d, (1445, 135), "3-Branch Conditional Human Review", font(18, "SemiBold"), INK, "mm")
    revs = [
        ((1340, 170, 1550, 290), "r_pass · PASS", ["Auto-approve for the", "RTE 25% lottery"], "#DCFCE7", "#16A34A", GREEN),
        ((1340, 355, 1550, 475), "r_fail · FAIL", ["Reject with a defect", "notice naming rules"], "#FEE2E2", "#DC2626", RED),
        ((1340, 540, 1550, 660), "r_review · NEEDS_REVIEW", ["Escalate to a", "verification officer"], "#FEF3C7", "#D97706", AMBER),
    ]
    for b, t, l, f, o, tc in revs:
        box(d, b, t, l, f, o, tcol=tc, tsize=16 if "NEEDS" in t else 18)
    d.line([(1290 * S, 415 * S), (1315 * S, 415 * S)], fill="#374151", width=3 * S)
    d.line([(1315 * S, 230 * S), (1315 * S, 600 * S)], fill="#374151", width=3 * S)
    conds = [(230, "route_pass = true"), (415, "route_fail = true"), (600, "route_fail ≠ true and route_pass ≠ true")]
    for yy, c in conds:
        arrow(d, (1315, yy), (1338, yy))

    # footer notes
    rect(d, (50, 730, 1550, 860), fill="#F9FAFB", outline=GRID, width=1.5, radius=12)
    notes = [
        "Why the split: BharatGen Playground limits one question to 4 pages (HTTP 400 \"A question can include up to 4 pages.\"), so each Extract reads ≤ 3 pages.",
        "Cost: 3 Extract steps × 5 credits = 15 credits per pack; Document (verify off), Check and Review blocks are free.",
        "Separation of duties: Patram 1.5 only reads fields; eligibility, cross-document consistency and routing are decided by fixed rules in c1, and a person confirms every branch.",
        "Branch conditions: r_pass when route_pass = true · r_fail when route_fail = true · r_review when neither route flag is true.",
    ]
    for k, n in enumerate(notes):
        text(d, (74, 756 + k * 26), n, font(15), MUTED if k < 3 else "#6B7280", "lm")
    img.save(f"{OUT}/architecture_diagram.png", dpi=DPI)
    return img

if __name__ == "__main__":
    for f in (confusion, safety, architecture):
        im = f()
        print(f.__name__, im.size)
