#!/usr/bin/env python3
"""Assign report series colours so that RESOLUTION NEIGHBOURS are the most
distinguishable pairs.

Motivation: report_template.html colours each subarray's curve by a fixed
``SLOT`` map (name -> ``--s-<slug>`` CSS variable, four theme blocks: light
default, dark media-query, ``[data-theme=light]``, ``[data-theme=dark]``).
The map was hand-picked by "family" (spiral=green, core=blue, ...); that
grouping is cosmetic and has nothing to do with which curves actually sit
close together on the resolution axis, which is what a reader needs to tell
apart at a glance. This script re-derives the assignment from data: it reads
each subarray's *untapered natural-weight point-source resolution*
(``res_nat``, mas at the 30 GHz reference) from ``sa_select/data/revf_curves.csv``,
builds a small palette of light/dark colour pairs, and searches for the
assignment that keeps resolution-neighbours maximally separated in colour --
in both themes, and under a simulated red-green colour-vision deficiency, not
just to a normal-vision eye.

Run standalone: prints a report table plus ready-to-paste JS/CSS.
Run with ``--check``: parses report_template.html and exits non-zero if its
current colours differ from what this script would assign (drift detector;
does not modify the template).

No new pip dependencies -- only numpy (already a project dependency) plus
the standard library. The colour-science helpers (CIEDE2000, OKLab/OKLCH,
WCAG contrast, a deuteranopia simulation) are implemented from their
published formulas below rather than imported from a colour package, per
the "CASA-free, no new deps" constraint for this repo.
"""
from __future__ import annotations

import argparse
import csv
import random
import re
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
CURVES_CSV = REPO_ROOT / "sa_select" / "data" / "revf_curves.csv"
TEMPLATE_HTML = Path(__file__).resolve().parent / "report_template.html"
FIGURE_PNG = REPO_ROOT / "docs" / "figures" / "series_colors.png"

SEED = 20260924  # fixed -> deterministic output (today's date, arbitrary but stable)

# ---------------------------------------------------------------------------
# 1. Colour-science primitives (CIEDE2000, OKLab/OKLCH, WCAG contrast, a CVD
#    simulation). All operate on numpy arrays; no new dependency.
# ---------------------------------------------------------------------------


def hex_to_srgb01(hexstr):
    hexstr = hexstr.lstrip("#")
    return np.array([int(hexstr[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def srgb01_to_hex(rgb):
    rgb = np.clip(rgb, 0.0, 1.0)
    return "#" + "".join("%02x" % round(c * 255) for c in rgb)


def srgb_to_linear(c):
    c = np.asarray(c, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=float), 0.0, None)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


# CIE XYZ (D65) <-> Lab, for CIEDE2000 -------------------------------------

_RGB2XYZ = np.array([
    [0.4124564, 0.3575761, 0.1804375],
    [0.2126729, 0.7151522, 0.0721750],
    [0.0193339, 0.1191920, 0.9503041],
])
_WHITE_D65 = np.array([0.95047, 1.0, 1.08883])


def srgb_hex_to_lab(hexstr):
    rgb_lin = srgb_to_linear(hex_to_srgb01(hexstr))
    xyz = _RGB2XYZ @ rgb_lin
    t = xyz / _WHITE_D65
    delta = 6.0 / 29.0

    def f(x):
        return np.where(x > delta ** 3, np.cbrt(x), x / (3 * delta ** 2) + 4.0 / 29.0)

    fx, fy, fz = f(t[0]), f(t[1]), f(t[2])
    return np.array([116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)])


def ciede2000(lab1, lab2):
    """CIEDE2000 colour difference (Sharma, Wu & Dalal 2005 reference form)."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cbar = (C1 + C2) / 2.0
    G = 0.5 * (1 - np.sqrt(Cbar ** 7 / (Cbar ** 7 + 25.0 ** 7)))
    a1p, a2p = a1 * (1 + G), a2 * (1 + G)
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)

    def hue(ap, b):
        if ap == 0 and b == 0:
            return 0.0
        h = np.degrees(np.arctan2(b, ap))
        return h + 360.0 if h < 0 else h

    h1p, h2p = hue(a1p, b1), hue(a2p, b2)
    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    else:
        dh = h2p - h1p
        dh = dh - 360 if dh > 180 else (dh + 360 if dh < -180 else dh)
        dhp = dh
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp) / 2.0)

    Lbarp, Cbarp = (L1 + L2) / 2.0, (C1p + C2p) / 2.0
    if C1p * C2p == 0:
        hbarp = h1p + h2p
    else:
        hsum, hdiff = h1p + h2p, abs(h1p - h2p)
        if hdiff <= 180:
            hbarp = hsum / 2.0
        elif hsum < 360:
            hbarp = (hsum + 360) / 2.0
        else:
            hbarp = (hsum - 360) / 2.0

    T = (1 - 0.17 * np.cos(np.radians(hbarp - 30))
         + 0.24 * np.cos(np.radians(2 * hbarp))
         + 0.32 * np.cos(np.radians(3 * hbarp + 6))
         - 0.20 * np.cos(np.radians(4 * hbarp - 63)))
    d_theta = 30 * np.exp(-(((hbarp - 275) / 25.0) ** 2))
    Rc = 2 * np.sqrt(Cbarp ** 7 / (Cbarp ** 7 + 25.0 ** 7))
    Sl = 1 + (0.015 * (Lbarp - 50) ** 2) / np.sqrt(20 + (Lbarp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbarp, 1 + 0.015 * Cbarp * T
    Rt = -np.sin(np.radians(2 * d_theta)) * Rc

    return float(np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2
                         + Rt * (dCp / Sc) * (dHp / Sh)))


def delta_e2000_hex(hex1, hex2):
    return ciede2000(srgb_hex_to_lab(hex1), srgb_hex_to_lab(hex2))


# OKLab / OKLCH (Ottosson 2020) -- used only to *generate* candidate hues on
# a perceptually-even wheel with gamut-aware chroma; CIEDE2000 (above) is
# what actually scores distances.

_M1 = np.array([
    [0.4122214708, 0.5363325363, 0.0514459929],
    [0.2119034982, 0.6806995451, 0.1073969566],
    [0.0883024619, 0.2817188376, 0.6299787005],
])
_M2 = np.array([
    [0.2104542553, 0.7936177850, -0.0040720468],
    [1.9779984951, -2.4285922050, 0.4505937099],
    [0.0259040371, 0.7827717662, -0.8086757660],
])
_M1_INV, _M2_INV = np.linalg.inv(_M1), np.linalg.inv(_M2)


def oklch_to_srgb01(L, C, h_deg, return_in_gamut=False):
    a, b = C * np.cos(np.radians(h_deg)), C * np.sin(np.radians(h_deg))
    lms_ = _M2_INV @ np.array([L, a, b])
    rgb_lin = _M1_INV @ (lms_ ** 3)
    in_gamut = bool(np.all(rgb_lin >= -1e-6) and np.all(rgb_lin <= 1 + 1e-6))
    rgb = linear_to_srgb(np.clip(rgb_lin, 0.0, 1.0))
    return (rgb, in_gamut) if return_in_gamut else rgb


def max_chroma_in_gamut(L, h_deg, c_hi=0.37, iters=28):
    lo, hi = 0.0, c_hi
    for _ in range(iters):
        mid = (lo + hi) / 2.0
        _, ok = oklch_to_srgb01(L, mid, h_deg, return_in_gamut=True)
        lo, hi = (mid, hi) if ok else (lo, mid)
    return lo


# WCAG contrast --------------------------------------------------------------

def relative_luminance_hex(hexstr):
    r, g, b = srgb_to_linear(hex_to_srgb01(hexstr))
    return float(0.2126 * r + 0.7152 * g + 0.0722 * b)


def contrast_ratio(hex1, hex2):
    L1, L2 = relative_luminance_hex(hex1), relative_luminance_hex(hex2)
    lighter, darker = max(L1, L2), min(L1, L2)
    return (lighter + 0.05) / (darker + 0.05)


# Machado, Oliveira & Fernandes (2009) deuteranopia simulation, severity 1.0.
# Matrix operates on LINEAR sRGB; rows sum to 1 (published normalization).

_DEUTERANOPIA = np.array([
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.011820, 0.042940, 0.968881],
])


def simulate_deuteranopia_hex(hexstr):
    rgb_lin = srgb_to_linear(hex_to_srgb01(hexstr))
    sim_lin = np.clip(_DEUTERANOPIA @ rgb_lin, 0.0, 1.0)
    return srgb01_to_hex(linear_to_srgb(sim_lin))


def delta_e2000_deuteranopia_hex(hex1, hex2):
    return delta_e2000_hex(simulate_deuteranopia_hex(hex1), simulate_deuteranopia_hex(hex2))


# ---------------------------------------------------------------------------
# 2. res_nat per subarray (untapered natural-weight point-source resolution,
#    mas, 30 GHz reference) -- read from the curve table, not hard-coded.
# ---------------------------------------------------------------------------

# SLOT names with no rows in revf_curves.csv (measured once, then dropped from
# the offered set -- see curvegen/collect.py's DEFERRED / "core_mid.csv"
# comment). Value is the QA cross-check nat_sim (mas, 30 GHz) already carried
# in curvegen/make_report.py's data["qa"] table, so it stays consistent with
# that record if it's ever revisited.
EXTRAS_RES_NAT_MAS = {
    "core+mid": 17.81,
}


def load_res_nat_mas(csv_path=CURVES_CSV):
    """res_nat (mas, 30 GHz) per subarray: the natural-weighting, zero-taper,
    zero-robust row's resolution_arcsec_30ghz, times 1000."""
    res = {}
    with open(csv_path, newline="") as f:
        for row in csv.DictReader(f):
            if row["weighting"] == "natural" and row["taper_arcsec_30ghz"] == "" \
                    and row["robust"] == "":
                name = row["subarray"]
                mas = float(row["resolution_arcsec_30ghz"]) * 1000.0
                if name in res and abs(res[name] - mas) > 1e-6:
                    raise ValueError(f"duplicate/conflicting res_nat rows for {name!r}")
                res[name] = mas
    return res


# ---------------------------------------------------------------------------
# 3. SLOT map / slug derivation -- must match report_template.html exactly.
# ---------------------------------------------------------------------------

def slug(name):
    return name.replace("+", "-")


SLOT_NAMES = [
    "core", "spiral", "mid", "core+spiral", "spiral+mid", "core+mid", "main",
    "core-inner", "long", "mid+long", "spiral+mid+long", "main+long",
    "spiral+core-outer", "mid+spiral+core-outer",
    "long+mid+spiral+core-outer", "spiral+5", "spiral+10",
    "mid+spiral+5", "mid+spiral+10",
]

# UI tokens the series palette must stay clear of (contrast/warning/good/flag
# colours -- reused meaning elsewhere in the page, never as a "series 4").
# --good/--warning are theme-invariant in the template; --flag-row is an rgba
# wash, approximated here by its solid hue for the ΔE check.
RESERVED_LIGHT = {"muted": "#898781", "warning": "#fab219", "good": "#0ca30c",
                  "flag_red": "#c62828"}
RESERVED_DARK = {"muted": "#898781", "warning": "#fab219", "good": "#0ca30c",
                 "flag_red": "#ff6363"}
RESERVED_MIN_DE = 12.0  # documented choice: comfortably below the 15 normal-vision
                        # series floor (these are single reserved tokens, not
                        # another series, so a slightly looser gate is fine)

PAGE_LIGHT, SURFACE_LIGHT = "#f9f9f7", "#fcfcfb"
PAGE_DARK, SURFACE_DARK = "#0d0d0d", "#1a1a19"
CONTRAST_MIN = 3.0

# ---------------------------------------------------------------------------
# 4. Candidate palette: light/dark hex PAIRS, one hue family per pair, tuned
#    for the light and dark report backgrounds. >= 20 candidates required;
#    we generate 23 hues on an even wheel (OKLCH, gamut-aware chroma) plus one
#    reserved near-grey pair (at most one series may end up desaturated).
# ---------------------------------------------------------------------------

N_HUE_CANDIDATES = 44
LIGHT_L, DARK_L = 0.60, 0.58   # OKLCH L targets, mid-band per palette.md (light
                               # 0.43-0.77, dark 0.48-0.67)
CHROMA_FRACTION = 0.90         # fraction of gamut-max chroma to use (keeps a
                               # little headroom rather than clipping at the edge)
CHROMA_FLOOR = 0.10            # OKLCH C below this reads as grey (color-formula.md)


def _tune_for_contrast(h_deg, target_L, backgrounds, darker_is_safer):
    """Nudge L within the mode's band until contrast clears CONTRAST_MIN
    against both backgrounds, holding hue fixed and re-deriving chroma."""
    lo, hi = (0.43, 0.77) if darker_is_safer is None else (0.48, 0.67)
    L = target_L
    for _ in range(40):
        C = max_chroma_in_gamut(L, h_deg) * CHROMA_FRACTION
        hexval = srgb01_to_hex(oklch_to_srgb01(L, C, h_deg))
        worst = min(contrast_ratio(hexval, bg) for bg in backgrounds)
        if worst >= CONTRAST_MIN:
            return hexval, C
        # On a light page, darker marks read better; on a dark page, lighter
        # marks do. Step L a little and retry.
        step = -0.02 if darker_is_safer else 0.02
        L = min(max(L + step, lo), hi)
    return hexval, C  # best effort; caller checks contrast again and can drop it


def generate_hue_candidates():
    cands = []
    for i in range(N_HUE_CANDIDATES):
        h = 360.0 * i / N_HUE_CANDIDATES
        light_hex, cL = _tune_for_contrast(h, LIGHT_L, (PAGE_LIGHT, SURFACE_LIGHT),
                                            darker_is_safer=True)
        dark_hex, cD = _tune_for_contrast(h, DARK_L, (PAGE_DARK, SURFACE_DARK),
                                           darker_is_safer=False)
        cands.append(dict(hue=h, light=light_hex, dark=dark_hex,
                           c_light=cL, c_dark=cD, grey=False))
    return cands


def generate_grey_candidate():
    # A single deliberately-desaturated pair (cool grey), reserved for at most
    # one series -- e.g. one that turns out isolated in resolution and can
    # afford to give up hue-based separation.
    h = 250.0
    light_hex = srgb01_to_hex(oklch_to_srgb01(0.55, 0.02, h))
    dark_hex = srgb01_to_hex(oklch_to_srgb01(0.60, 0.02, h))
    return dict(hue=h, light=light_hex, dark=dark_hex, c_light=0.02, c_dark=0.02,
                grey=True)


def build_candidate_pool():
    pool = generate_hue_candidates() + [generate_grey_candidate()]
    kept = []
    for cand in pool:
        if contrast_ratio(cand["light"], PAGE_LIGHT) < CONTRAST_MIN and \
           contrast_ratio(cand["light"], SURFACE_LIGHT) < CONTRAST_MIN:
            continue
        if contrast_ratio(cand["dark"], PAGE_DARK) < CONTRAST_MIN and \
           contrast_ratio(cand["dark"], SURFACE_DARK) < CONTRAST_MIN:
            continue
        de_light = min(delta_e2000_hex(cand["light"], v) for v in RESERVED_LIGHT.values())
        de_dark = min(delta_e2000_hex(cand["dark"], v) for v in RESERVED_DARK.values())
        if min(de_light, de_dark) < RESERVED_MIN_DE:
            continue
        # Chroma floor: below it a hue reads as grey (color-formula.md check 3).
        # The one deliberately-desaturated candidate is exempt -- it's already
        # capped at exactly one by construction (generate_grey_candidate
        # returns a single pair), which is what keeps "at most one near-grey
        # series" true by construction rather than by this filter.
        if not cand["grey"] and (cand["c_light"] < CHROMA_FLOOR or cand["c_dark"] < CHROMA_FLOOR):
            continue
        kept.append(cand)
    return kept


# ---------------------------------------------------------------------------
# 5. The optimizer: which candidate goes to which subarray.
# ---------------------------------------------------------------------------

DEUTER_WEIGHT = 0.5     # secondary term weight (documented choice: normal-vision
                        # ΔE dominates, deuteranopia ΔE breaks red/green-only ties)
PRIORITY_DEX = 0.3      # "close" pairs per bmason's spec
PRIORITY_FACTOR = 2.0
CLOSENESS_K = 0.3       # weight(d) = 1 + k/(d + 0.02)
CLOSENESS_EPS = 0.02


def pair_score(cand_a, cand_b):
    """Effective colour distance between two candidates: the worse-of-both-
    themes normal-vision ΔE00, plus a weighted worse-of-both-themes
    deuteranopia-simulated ΔE00 so a pair that only differs in a red/green
    axis doesn't score as "distinct"."""
    de_light = delta_e2000_hex(cand_a["light"], cand_b["light"])
    de_dark = delta_e2000_hex(cand_a["dark"], cand_b["dark"])
    normal = min(de_light, de_dark)
    deu_light = delta_e2000_deuteranopia_hex(cand_a["light"], cand_b["light"])
    deu_dark = delta_e2000_deuteranopia_hex(cand_a["dark"], cand_b["dark"])
    deuter = min(deu_light, deu_dark)
    return normal + DEUTER_WEIGHT * deuter, normal, deuter, de_light, de_dark, deu_light, deu_dark


def closeness_weight(d_dex):
    w = 1.0 + CLOSENESS_K / (d_dex + CLOSENESS_EPS)
    return w * PRIORITY_FACTOR if d_dex < PRIORITY_DEX else w


N_RESTARTS = 6  # independent SA runs from different (but fixed) seeds; keep the best


def optimize_assignment(names, res_nat, candidates, seed=SEED, sa_steps=40000):
    """names: ordered list of subarray names to place (excludes 'leftover'
    extras like core+mid). candidates: pool, len(candidates) >= len(names).
    Returns dict name -> candidate index, deterministic for a fixed seed
    (runs N_RESTARTS independent annealings from seed, seed+1, ... and keeps
    the best -- still fully reproducible, just less sensitive to any one
    run's luck)."""
    n = len(names)
    d = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            d[i, j] = abs(np.log10(res_nat[names[i]] / res_nat[names[j]]))
    weight = np.array([[closeness_weight(d[i, j]) if i != j else 0.0
                        for j in range(n)] for i in range(n)])
    priority = d < PRIORITY_DEX
    np.fill_diagonal(priority, False)

    m = len(candidates)
    combined = np.zeros((m, m))
    normal_only = np.zeros((m, m))
    for a in range(m):
        for b in range(a + 1, m):
            s, normal, *_ = pair_score(candidates[a], candidates[b])
            combined[a, b] = combined[b, a] = s
            normal_only[a, b] = normal_only[b, a] = normal

    all_idx = list(range(m))

    def fitness(assign):
        # pairwise score matrix for the current assignment. Two lexicographic
        # levels per bmason's spec, approximated as a weighted sum with a big
        # gap between them (SA works on a scalar, so exact lexicographic
        # ordering isn't available; the weight gap keeps level 2 from ever
        # outweighing level 1 over the score ranges seen here):
        #  1) worst PRIORITY pair (d < 0.3 dex, bmason's "close" cut)
        #  2) closeness-weighted sum over ALL pairs -- this still discourages
        #     far-apart pairs from sharing a near-duplicate hue (weight(d)
        #     never reaches zero), it just doesn't hard-floor them the way
        #     priority pairs are. With ~18 simultaneously-visible series and
        #     a categorical palette, some hue reuse among resolution-distant
        #     pairs is structurally unavoidable (see dataviz skill's
        #     all-pairs cap note) -- that's what the legend + direct labels
        #     are for, so identity is never colour-alone.
        sub_scores = np.array([[combined[assign[i], assign[j]] for j in range(n)]
                                for i in range(n)])
        pri_vals = sub_scores[priority]
        min_priority = float(pri_vals.min()) if pri_vals.size else 100.0
        weighted_sum = float((weight * sub_scores).sum()) / max(1, int(weight.astype(bool).sum()))
        fit = 1000.0 * min_priority + weighted_sum
        return fit, min_priority, weighted_sum

    def polish(assign, fit):
        # Deterministic hill-climb: exhaustive pairwise swaps among placed
        # subarrays, then swaps of one placed subarray onto an unused
        # candidate, repeated until neither improves.
        improved = True
        while improved:
            improved = False
            for i in range(n):
                for j in range(i + 1, n):
                    trial = list(assign)
                    trial[i], trial[j] = trial[j], trial[i]
                    trial_fit, *_ = fitness(trial)
                    if trial_fit > fit:
                        assign, fit = trial, trial_fit
                        improved = True
            unused = [c for c in all_idx if c not in assign]
            for i in range(n):
                for c in unused:
                    trial = list(assign)
                    trial[i] = c
                    trial_fit, *_ = fitness(trial)
                    if trial_fit > fit:
                        assign, fit = trial, trial_fit
                        improved = True
        return assign, fit

    def run_once(this_seed):
        rng = random.Random(this_seed)
        assign = rng.sample(all_idx, n)
        best_assign, best_fit, _, _ = (assign, *fitness(assign))
        cur_assign, cur_fit = list(assign), best_fit
        T0, T1 = 8.0, 0.02
        for step in range(sa_steps):
            T = T0 * (T1 / T0) ** (step / sa_steps)
            cand = list(cur_assign)
            if rng.random() < 0.6:
                i, j = rng.sample(range(n), 2)
                cand[i], cand[j] = cand[j], cand[i]
            else:
                i = rng.randrange(n)
                unused = [c for c in all_idx if c not in cand]
                if not unused:
                    continue
                cand[i] = rng.choice(unused)
            new_fit, *_ = fitness(cand)
            if new_fit >= cur_fit or rng.random() < np.exp((new_fit - cur_fit) / T):
                cur_assign, cur_fit = cand, new_fit
                if new_fit > best_fit:
                    best_assign, best_fit = list(cand), new_fit
        return polish(best_assign, best_fit)

    overall_best_assign, overall_best_fit = None, -np.inf
    for r in range(N_RESTARTS):
        assign, fit = run_once(seed + r)
        if fit > overall_best_fit:
            overall_best_assign, overall_best_fit = assign, fit

    return ({names[i]: overall_best_assign[i] for i in range(n)},
            combined, normal_only, d)


def place_extra(name, res_nat_value, names, assignment, candidates, res_nat):
    """Give a not-currently-offered SLOT name (only core+mid today) the best
    UNUSED candidate -- "leftover" in the sense that it never constrains the
    main 18's search, but scored the same two-level way the main optimizer is
    (priority-neighbour floor, then the closeness-weighted sum) so it doesn't
    land on a near-duplicate of a close neighbour either. This subarray is
    currently dropped from every rendered report (curvegen/collect.py's
    DEFERRED set), so this only matters if it's ever reinstated."""
    used = set(assignment.values())
    unused = [c for c in range(len(candidates)) if c not in used]
    if not unused:
        unused = list(range(len(candidates)))  # degrade gracefully if pool is tight

    dists = {nm: abs(np.log10(res_nat_value / res_nat[nm])) for nm in names}
    priority_neighbors = [nm for nm in names if dists[nm] < PRIORITY_DEX]

    def objective(c):
        scores = {nm: pair_score(candidates[c], candidates[assignment[nm]])[0]
                  for nm in names}
        min_priority = min((scores[nm] for nm in priority_neighbors), default=100.0)
        weighted_sum = sum(closeness_weight(dists[nm]) * scores[nm] for nm in names)
        return 1000.0 * min_priority + weighted_sum

    return max(unused, key=objective)


# ---------------------------------------------------------------------------
# 6. Reporting: table, JS/CSS blocks, --check mode, swatch figure.
# ---------------------------------------------------------------------------

def nearest_neighbor(name, names, res_nat):
    others = [n for n in names if n != name]
    return min(others, key=lambda o: abs(np.log10(res_nat[name] / res_nat[o])))


def build_report(offered_names, extra_names, res_nat, candidates, assignment, combined):
    all_names = offered_names + extra_names
    order = sorted(all_names, key=lambda n: res_nat[n])

    lines = []
    lines.append(f"{'name':<28} {'res_nat(mas)':>13} {'light':>8} {'dark':>8} "
                  f"{'nearest':<28} {'dE(min,both themes)':>20}")
    for name in order:
        nn = nearest_neighbor(name, all_names, res_nat)
        c_self = candidates[assignment[name]]
        c_nn = candidates[assignment[nn]]
        _, normal, *_ = pair_score(c_self, c_nn)
        lines.append(f"{name:<28} {res_nat[name]:>13.4f} {c_self['light']:>8} "
                      f"{c_self['dark']:>8} {nn:<28} {normal:>20.2f}")
    table = "\n".join(lines)

    slot_js = "const SLOT = {" + ", ".join(
        f'"{n}":"--s-{slug(n)}"' for n in SLOT_NAMES) + "};"

    def css_block(theme):
        parts = []
        for n in SLOT_NAMES:
            hexval = candidates[assignment[n]][theme]
            parts.append(f"--s-{slug(n)}: {hexval};")
        # wrap at ~3 per line to match the template's existing style
        wrapped, cur = [], []
        for i, p in enumerate(parts):
            cur.append(p)
            if len(cur) == 3 or i == len(parts) - 1:
                wrapped.append("  " + " ".join(cur))
                cur = []
        return "\n".join(wrapped)

    return table, slot_js, css_block("light"), css_block("dark")


def parse_template_colors(html_text):
    """Pull the SLOT map and the four --s-* blocks' hex values out of
    report_template.html, for --check drift detection."""
    slot_match = re.search(r"const SLOT = \{(.*?)\};", html_text, re.S)
    slot = {}
    if slot_match:
        for name, var in re.findall(r'"([^"]+)":"(--s-[a-z0-9-]+)"', slot_match.group(1)):
            slot[name] = var
    # Collect every --s-<slug>: #hex occurrence, in file order; group into
    # blocks of len(slot) each (default light, dark media query, light attr,
    # dark attr), matching the template's known structure.
    hexes = re.findall(r"(--s-[a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", html_text)
    return slot, hexes


def check_template(offered_names, extra_names, res_nat, candidates, assignment):
    if not TEMPLATE_HTML.exists():
        print(f"--check: template not found at {TEMPLATE_HTML}", file=sys.stderr)
        return 2
    html_text = TEMPLATE_HTML.read_text()
    slot, hexes = parse_template_colors(html_text)
    all_names = offered_names + extra_names
    expected_vars = {f"--s-{slug(n)}" for n in SLOT_NAMES}
    current_vars = set(slot.values())
    if expected_vars != current_vars:
        print("--check: SLOT map var set differs from this script's SLOT_NAMES", file=sys.stderr)
        return 1
    # Compare only the first (default :root, light) block's worth of values,
    # keyed by var name, against this script's light assignment.
    seen = {}
    for var, hexval in hexes:
        seen.setdefault(var, []).append(hexval)
    mismatches = []
    for n in all_names:
        var = f"--s-{slug(n)}"
        want_light = candidates[assignment[n]]["light"]
        have = seen.get(var, [])
        if not have or have[0].lower() != want_light.lower():
            mismatches.append((n, var, have[0] if have else None, want_light))
    if mismatches:
        print("--check: template colours differ from current assignment:", file=sys.stderr)
        for n, var, have, want in mismatches:
            print(f"  {n} ({var}): template={have} assigned={want}", file=sys.stderr)
        return 1
    print("--check: template colours match the current assignment.")
    return 0


def _render_theme_panel(order, res_nat, candidates, assignment, theme, bg, ink):
    """One fully self-contained figure (own canvas background, own margins)
    for one theme. Kept as a separate Figure -- not a subplot sharing one
    canvas with the other theme -- so this panel's dark-on-light or
    light-on-dark text never ends up drawn over the OTHER panel's
    background in the margins outside the axes."""
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(11, 4.6))
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    for i, n in enumerate(order):
        x = res_nat[n]
        c = candidates[assignment[n]][theme]
        ax.plot([x, x], [i - 0.32, i + 0.32], color=c, linewidth=6,
                solid_capstyle="round")
        ax.text(x, i + 0.42, n, color=ink, fontsize=8, ha="center", va="bottom")
    ax.set_xscale("log")
    ax.set_yticks([])
    ax.set_xlabel("res_nat (mas, 30 GHz)", color=ink)
    ax.set_title(f"{theme} background", color=ink)
    ax.tick_params(colors=ink)
    for spine in ax.spines.values():
        spine.set_color(ink)
    ax.set_ylim(-1, len(order) + 1.7)
    fig.tight_layout()
    return fig


def write_swatch_figure(offered_names, extra_names, res_nat, candidates, assignment, path=FIGURE_PNG):
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image

    all_names = offered_names + extra_names
    order = sorted(all_names, key=lambda n: res_nat[n])

    panels = []
    for theme, bg, ink in [("light", PAGE_LIGHT, "#0b0b0b"), ("dark", PAGE_DARK, "#ffffff")]:
        fig = _render_theme_panel(order, res_nat, candidates, assignment, theme, bg, ink)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=140, facecolor=fig.get_facecolor())
        plt.close(fig)
        buf.seek(0)
        panels.append(Image.open(buf).convert("RGB"))

    width = max(p.width for p in panels)
    combined = Image.new("RGB", (width, sum(p.height for p in panels)))
    y = 0
    for p in panels:
        combined.paste(p, (0, y))
        y += p.height
    path.parent.mkdir(parents=True, exist_ok=True)
    combined.save(path)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                     help="compare against report_template.html's current colours; "
                          "exit nonzero on drift, do not modify the template")
    ap.add_argument("--no-figure", action="store_true",
                     help="skip writing docs/figures/series_colors.png")
    ap.add_argument("--sa-steps", type=int, default=40000)
    args = ap.parse_args()

    res_nat = load_res_nat_mas()
    offered_names = [n for n in SLOT_NAMES if n in res_nat]
    extra_names = [n for n in SLOT_NAMES if n not in res_nat]
    missing = set(extra_names) - set(EXTRAS_RES_NAT_MAS)
    if missing:
        raise SystemExit(f"SLOT names with no CSV rows and no EXTRAS_RES_NAT_MAS "
                          f"entry: {sorted(missing)}")
    for n in extra_names:
        res_nat[n] = EXTRAS_RES_NAT_MAS[n]

    candidates = build_candidate_pool()
    if len(candidates) < len(offered_names):
        raise SystemExit(f"only {len(candidates)} candidates survived filtering, "
                          f"need >= {len(offered_names)}")

    assignment, combined, normal_only, d = optimize_assignment(
        offered_names, res_nat, candidates, sa_steps=args.sa_steps)
    for n in extra_names:
        assignment[n] = place_extra(n, res_nat[n], offered_names, assignment,
                                     candidates, res_nat)

    if args.check:
        sys.exit(check_template(offered_names, extra_names, res_nat, candidates, assignment))

    table, slot_js, css_light, css_dark = build_report(
        offered_names, extra_names, res_nat, candidates, assignment, combined)

    print(f"# {len(candidates)} candidates survived contrast/reserved-colour filtering "
          f"(pool of {N_HUE_CANDIDATES} hues + 1 grey)")
    print()
    print(table)
    print()
    print("// paste into report_template.html, replacing the existing const SLOT = {...};")
    print(slot_js)
    print()
    print("/* default :root (light) and :root[data-theme=\"light\"] blocks */")
    print(css_light)
    print()
    print("/* @media (prefers-color-scheme: dark) and :root[data-theme=\"dark\"] blocks */")
    print(css_dark)

    if not args.no_figure:
        write_swatch_figure(offered_names, extra_names, res_nat, candidates, assignment)
        print(f"\n# wrote {FIGURE_PNG}")


if __name__ == "__main__":
    main()
