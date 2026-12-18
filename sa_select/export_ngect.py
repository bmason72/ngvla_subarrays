"""Export ngECT sensitivity curves (Rev F, Rev D, Rev C.01) as scipy PPoly JSON.

One file per released 4 h track campaign (``RELEASED_TRACK_CAMPAIGNS``).  Each
file is readable by code written for Michael Stroh's ``subarray_data.json``:
every subarray entry carries the six legacy top-level fields ``b_min``,
``b_max``, ``N_ant``, ``theta_nat_30_GHz``, ``spline_type`` ("cubic") and
``spline_params`` ([c, x] for ``scipy.interpolate.PPoly``; x = log10(theta_mas),
y = eta).  The legacy spline is the POINT-SOURCE curve.  Everything else is a
flat, removable extra field (``strip_to_legacy`` / ``--legacy-only`` removes
them).  Rev F additionally carries the imaging (skirt <= 0.10) curve in the
same fields with an ``_img`` suffix; Rev D and Rev C are point source only
(release scope, docs/plans/WRAPUP.md item 1).

Two conventions differ deliberately from Stroh's table and are recorded in
``_meta``:

* angular coordinates here are geometric-mean FWHM in mas.  Stroh's delivered
  table used the quadrature sum of beam axes, inflating near-circular beams by
  about sqrt(2);
* ``b_min`` and ``b_max`` here are 3-D |B| baseline lengths from the
  campaign's ``subarrays*.csv`` (computed from the .cfg files); the
  convention is pending confirmation against the official Rev F configuration
  document.  How Stroh's values were derived is unverified.

The curve values come from the shared ``Envelope`` engine, not raw samples.
Point-source curves minimize eta.  Imaging curves use the strict skirt <= 0.10
engine choices where such a domain exists; for capped heterogeneous arrays
whose capped domain has no strict points, the exported imaging curve falls back
to the engine's relaxed best-achievable-skirt choices and marks that in the
curve's ``selection_policy_img`` field.

Schema and regeneration: docs/architecture/ngect-json-schema.md.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
from scipy.interpolate import PchipInterpolator, PPoly

from .curves import CurveLibrary, DATA_DIR, load_registry

GENERATOR = "sa_select/export_ngect.py"

# Released 4 h track campaigns exported by default: rev -> include imaging curve.
# Release scope (docs/plans/WRAPUP.md item 1): Rev F ships point-source and
# imaging curves; Rev D and Rev C.01 ship point-source only.  This mirrors
# curvegen/make_report.py RELEASE_COMBOS / RELEASE_PTSRC_ONLY.  Snapshot and
# MFS campaigns are not exported by default.
RELEASED_TRACK_CAMPAIGNS = {"revF": True, "revD": False, "revC": False}
SIM_MODE = "track"
DEFAULT_OUTPUT_DIR = DATA_DIR

LEGACY_FIELDS = (
    "b_min", "b_max", "N_ant", "theta_nat_30_GHz", "spline_type", "spline_params",
)
IMG_SUFFIX = "_img"

# Stroh's lookup names, used only where the subarray has no calc_name.
STROH_NAMES = {
    "core-inner": "coreInner",
    "spiral+core-outer": "spiral+outerCore",
    "mid+spiral+core-outer": "mid+spiral+outerCore",
}
GRID_DEX = 0.01
CONTIGUOUS_RATIO = 10 ** (2 * GRID_DEX)
IMAGING_SKIRT_MAX = 0.10
MAX_RELATIVE_SPLINE_ERROR = 0.009

CURVE_POINT_SOURCE = "point_source"
CURVE_IMAGING = "imaging_s0_0.10"

CURVE_FIELDS = (
    "spline_type", "spline_params", "spline_method", "domain_log10_theta_mas",
    "eta_min", "eta_max", "n_knots", "dropped_spans_log10_theta_mas",
    "selection_policy",
)

POLICY_POINT_SOURCE = "point_source_min_eta"
POLICY_STRICT = "strict_only"
POLICY_RELAXED_FALLBACK = "relaxed_best_achievable_no_strict_domain"


@dataclass
class ExportCurve:
    """Dense engine curve after export filtering and largest-run selection."""

    key: str
    raw_points: Sequence
    kept_points: Sequence
    dropped_spans_log10_theta_mas: List[List[float]]
    selection_policy: str
    log10_theta_mas: np.ndarray
    eta: np.ndarray


@dataclass
class SplineStats:
    """Export diagnostics useful for tests and final reporting."""

    max_relative_error: float
    curve_errors: Dict[Tuple[str, str], float]


def default_output_path(rev: str, output_dir: str = DEFAULT_OUTPUT_DIR) -> str:
    return os.path.join(
        output_dir, "ngect_subarray_data_%s_%s.json" % (rev.lower(), SIM_MODE))


def export_key(info) -> str:
    """Top-level lookup name for one subarray (see the schema doc).

    calc_name from the subarrays CSV if set, else Stroh's name where one
    exists, else our own subarray name.
    """
    return info.calc_name or STROH_NAMES.get(info.name, info.name)


def _meta(rev: str = "revF", skipped_subarrays: Optional[Sequence[str]] = None,
          samples_csv: Optional[str] = None, subarrays_csv: Optional[str] = None,
          imaging: bool = True, added_fields: Optional[Sequence[str]] = None
          ) -> Dict[str, object]:
    meta: Dict[str, object] = {
        "generator": GENERATOR,
        "data_provenance": "sa_select/data/%s (curvegen collect.py); "
                           "subarray metadata sa_select/data/%s"
                           % (samples_csv or "revf_curves.csv",
                              subarrays_csv or "subarrays.csv"),
        "rev": rev,
        "sim_mode": "4h_track",
        "reference_freq_GHz": 30.0,
        "legacy_fields": list(LEGACY_FIELDS),
        "added_fields": list(added_fields or []),
        "key_naming": (
            "top-level key = calc_name from the subarrays CSV if non-empty "
            "(e.g. core+spiral -> 'spiral+core'); else Stroh's name where one "
            "exists (core-inner -> 'coreInner', spiral+core-outer -> "
            "'spiral+outerCore', mid+spiral+core-outer -> "
            "'mid+spiral+outerCore'); else our subarray name. Our name is "
            "always in the 'sa_name' field."
        ),
        "eta_definition": (
            "dirty-image rms at the operating point divided by the "
            "natural-untapered dirty rms, at the 30 GHz reference. "
            "Convention warning: theta here is geometric-mean FWHM in mas; "
            "mstroh/subarray_data.json thetas are quadrature-sum values, "
            "about sqrt(2) larger for near-circular beams (see "
            "docs/architecture/mstroh_comparison.md finding 1). Convention "
            "warning: b_min/b_max here are 3-D |B| baseline lengths from the "
            "campaign's .cfg files; this convention is pending confirmation "
            "against the official Rev F configuration document, and the "
            "derivation of Stroh's b_min/b_max is unverified."
        ),
        "beam_cap_units": "arcsec at 30 GHz",
        "spline_convention": "x = log10(theta_mas), y = eta, scipy PPoly [c, x]",
        "curve_selection_policy": (
            "Unsuffixed spline fields (the legacy spline) are the point_source "
            "engine min-eta curve."
            + (" Fields with suffix '_img' are the imaging (skirt <= 0.10) "
               "curve: strict where a strict capped-domain run exists; "
               "otherwise the engine relaxed best-achievable-skirt curve, "
               "marked selection_policy_img='relaxed_best_achievable_no_strict_domain'."
               if imaging else
               " This campaign is released point-source only: no imaging "
               "('_img') fields.")
        ),
        "knot_policy": (
            "seed knots are every 5th kept point plus endpoints; additional "
            "knots are inserted adaptively until dense-grid relative error is "
            "below %.3g" % MAX_RELATIVE_SPLINE_ERROR
        ),
        "skipped_subarrays": list(skipped_subarrays or []),
    }
    if meta["skipped_subarrays"]:
        meta["skipped_subarrays_reason"] = (
            "offered in the subarrays CSV (the offered set) but zero curve "
            "samples are tabulated yet for this subarray -- it is awaiting "
            "its curvegen campaign sweep (legitimate, temporary; see "
            "docs/plans/spiral-plus-campaign-plan.md). This export is "
            "partial: these subarrays have no entry below."
        )
    return meta


def _log10_theta_mas(point) -> float:
    if point.res <= 0:
        raise ValueError("curve point resolution must be positive")
    return math.log10(point.res * 1e3)


def _sort_points(points: Iterable) -> List:
    return sorted(points, key=lambda p: p.res)


def _strict_imaging_point(point) -> bool:
    return not bool(getattr(point, "relaxed", False)) and not bool(
        getattr(point, "traded", False)
    )


def _contiguous_runs(points: Sequence) -> List[Tuple[int, int]]:
    """Return half-open runs whose adjacent resolution ratio is contiguous."""

    if not points:
        return []
    runs: List[Tuple[int, int]] = []
    start = 0
    for idx, (left, right) in enumerate(zip(points, points[1:]), 1):
        if right.res / left.res > CONTIGUOUS_RATIO:
            runs.append((start, idx))
            start = idx
    runs.append((start, len(points)))
    return runs


def _largest_run(points: Sequence) -> Tuple[List, List]:
    """Keep the largest contiguous run, tie-breaking by wider log-domain."""

    runs = _contiguous_runs(points)
    if not runs:
        return [], []

    def rank(run: Tuple[int, int]) -> Tuple[int, float]:
        start, stop = run
        width = _log10_theta_mas(points[stop - 1]) - _log10_theta_mas(points[start])
        return stop - start, width

    best = max(runs, key=rank)
    kept = list(points[best[0] : best[1]])
    dropped: List = []
    for run in runs:
        if run != best:
            dropped.extend(points[run[0] : run[1]])
    return kept, dropped


def _dropped_spans(raw_points: Sequence, dropped_points: Sequence) -> List[List[float]]:
    dropped_ids = {id(point) for point in dropped_points}
    spans: List[List[float]] = []
    start = None
    last = None
    previous_dropped = None

    for point in raw_points:
        if id(point) not in dropped_ids:
            if start is not None and last is not None:
                spans.append([_log10_theta_mas(start), _log10_theta_mas(last)])
            start = last = previous_dropped = None
            continue

        if (
            start is not None
            and previous_dropped is not None
            and point.res / previous_dropped.res > CONTIGUOUS_RATIO
        ):
            spans.append([_log10_theta_mas(start), _log10_theta_mas(last)])
            start = point
        elif start is None:
            start = point
        last = point
        previous_dropped = point

    if start is not None and last is not None:
        spans.append([_log10_theta_mas(start), _log10_theta_mas(last)])
    return spans


def build_export_curve(lib: CurveLibrary, name: str, curve_key: str) -> ExportCurve:
    """Build the dense kept curve points used for one serialized spline."""

    cap = lib.subarrays[name].beam_cap_arcsec
    env = lib.envelope(name)
    if curve_key == CURVE_POINT_SOURCE:
        raw_points = _sort_points(env.curve(skirt_max=None, grid_dex=GRID_DEX, max_res=cap))
        candidate_points = raw_points
        initially_dropped: List = []
        policy = POLICY_POINT_SOURCE
    elif curve_key == CURVE_IMAGING:
        raw_points = _sort_points(
            env.curve(skirt_max=IMAGING_SKIRT_MAX, grid_dex=GRID_DEX, max_res=cap)
        )
        strict_points = [point for point in raw_points if _strict_imaging_point(point)]
        if strict_points:
            candidate_points = strict_points
            initially_dropped = [
                point for point in raw_points if not _strict_imaging_point(point)
            ]
            policy = POLICY_STRICT
        elif raw_points:
            candidate_points = raw_points
            initially_dropped = []
            policy = POLICY_RELAXED_FALLBACK
        else:
            raise ValueError("%s has no imaging engine curve points" % name)
    else:
        raise ValueError("unknown curve key %r" % (curve_key,))

    kept_points, out_of_run = _largest_run(candidate_points)
    if len(kept_points) < 2:
        raise ValueError("%s %s has fewer than two kept points" % (name, curve_key))

    dropped_points = list(initially_dropped) + out_of_run
    spans = _dropped_spans(raw_points, dropped_points)
    x = np.asarray([_log10_theta_mas(point) for point in kept_points], dtype=float)
    y = np.asarray([point.eta for point in kept_points], dtype=float)
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
        raise ValueError("%s %s has non-finite curve values" % (name, curve_key))
    if not np.all(np.diff(x) > 0):
        raise ValueError("%s %s log-resolution values are not increasing" % (name, curve_key))

    return ExportCurve(
        key=curve_key,
        raw_points=raw_points,
        kept_points=kept_points,
        dropped_spans_log10_theta_mas=spans,
        selection_policy=policy,
        log10_theta_mas=x,
        eta=y,
    )


def _initial_knot_indices(n_points: int) -> List[int]:
    return sorted(set([0, n_points - 1] + list(range(0, n_points, 5))))


def _fit_pchip_for_curve(curve: ExportCurve) -> Tuple[PchipInterpolator, float]:
    """Fit a PCHIP, refining the spec's 5-point seed until it is accurate."""

    x = curve.log10_theta_mas
    y = curve.eta
    knot_indices = _initial_knot_indices(len(x))

    while True:
        interp = PchipInterpolator(x[knot_indices], y[knot_indices])
        spline_y = interp(x)
        rel = np.abs(spline_y - y) / y
        max_rel = float(np.max(rel))
        if max_rel < MAX_RELATIVE_SPLINE_ERROR:
            return interp, max_rel

        worst_idx = int(np.argmax(rel))
        if worst_idx in knot_indices:
            missing = [idx for idx in range(len(x)) if idx not in knot_indices]
            if not missing:
                return interp, max_rel
            worst_idx = max(missing, key=lambda idx: rel[idx])
        knot_indices.append(worst_idx)
        knot_indices = sorted(set(knot_indices))


def serialize_curve(curve: ExportCurve) -> Tuple[Dict[str, object], float]:
    interp, max_rel = _fit_pchip_for_curve(curve)
    x = interp.x.tolist()
    c = interp.c.tolist()
    out = {
        "spline_type": "cubic",
        "spline_method": "pchip",
        "spline_params": [c, x],
        "domain_log10_theta_mas": [float(x[0]), float(x[-1])],
        "eta_min": float(np.min(curve.eta)),
        "eta_max": float(np.max(curve.eta)),
        "n_knots": int(len(x)),
        "dropped_spans_log10_theta_mas": curve.dropped_spans_log10_theta_mas,
        "selection_policy": curve.selection_policy,
    }
    return out, max_rel


def theta_nat_30_ghz_mas(lib: CurveLibrary, name: str) -> float:
    matches = [
        sample
        for sample in lib.samples.get(name, [])
        if sample.sample_status == "ok"
        and sample.weighting == "natural"
        and (sample.taper is None or sample.taper == 0.0)
    ]
    if len(matches) != 1:
        raise ValueError(
            "%s has %d natural untapered ok samples, expected 1"
            % (name, len(matches))
        )
    return float(matches[0].resolution * 1e3)


def build_subarray_entry(lib: CurveLibrary, name: str, imaging: bool = True
                         ) -> Tuple[Dict[str, object], Dict[str, float]]:
    info = lib.subarrays[name]
    entry: Dict[str, object] = {
        "b_min": float(info.b_min_m),
        "b_max": float(info.b_max_m),
        "N_ant": int(info.n_ant),
        "theta_nat_30_GHz": theta_nat_30_ghz_mas(lib, name),
        "sa_name": name,
        "beam_convention": "geometric_mean_fwhm_mas",
    }
    if info.beam_cap_arcsec is not None:
        entry["beam_cap_arcsec_30ghz"] = float(info.beam_cap_arcsec)

    errors: Dict[str, float] = {}
    keys = [(CURVE_POINT_SOURCE, "")]
    if imaging:
        keys.append((CURVE_IMAGING, IMG_SUFFIX))
    for curve_key, suffix in keys:
        curve = build_export_curve(lib, name, curve_key)
        fields, errors[curve_key] = serialize_curve(curve)
        for field, value in fields.items():
            entry[field + suffix] = value
    return entry, errors


def curve_fields(entry: Dict[str, object], curve_key: str) -> Dict[str, object]:
    """The per-curve field group of a flat entry, with suffixes removed."""
    suffix = IMG_SUFFIX if curve_key == CURVE_IMAGING else ""
    return {f: entry[f + suffix] for f in CURVE_FIELDS if f + suffix in entry}


def _added_fields(entries: Dict[str, Dict[str, object]]) -> List[str]:
    """Non-legacy per-entry field names; every entry must carry the same set."""
    sets = {tuple(sorted(set(e) - set(LEGACY_FIELDS) - {"beam_cap_arcsec_30ghz"}))
            for e in entries.values()}
    if len(sets) > 1:
        raise ValueError("subarray entries carry inconsistent added fields")
    added = set(sets.pop()) if sets else set()
    if any("beam_cap_arcsec_30ghz" in e for e in entries.values()):
        added.add("beam_cap_arcsec_30ghz")
    return sorted(added)


def build_export(lib: Optional[CurveLibrary] = None, rev: str = "revF",
                 imaging: Optional[bool] = None,
                 samples_csv: Optional[str] = None,
                 subarrays_csv: Optional[str] = None
                 ) -> Tuple[Dict[str, object], SplineStats]:
    """Build the full JSON dict for one campaign.

    ``imaging`` defaults to the release scope for ``rev``.
    """
    lib = lib or CurveLibrary()
    if imaging is None:
        imaging = RELEASED_TRACK_CAMPAIGNS.get(rev, False)
    curve_errors: Dict[Tuple[str, str], float] = {}
    skipped: List[str] = []
    entries: Dict[str, Dict[str, object]] = {}

    for name in lib.names():
        # A subarray can be offered (a row in the subarrays CSV) before its
        # curvegen campaign sweep has produced any tabulated samples -- that
        # is legitimate and temporary (see
        # docs/plans/spiral-plus-campaign-plan.md).  Skip it, but loudly: a
        # subarray with *some* samples that still fails to resolve exactly
        # one natural-untapered anchor is genuine data corruption and must
        # keep raising (theta_nat_30_ghz_mas below).
        if not lib.samples.get(name):
            skipped.append(name)
            continue
        entry, errors = build_subarray_entry(lib, name, imaging=imaging)
        key = export_key(lib.subarrays[name])
        if key in entries:
            raise ValueError(
                "export key %r is used by both %r and %r"
                % (key, entries[key]["sa_name"], name))
        entries[key] = entry
        for curve_key, error in errors.items():
            curve_errors[(name, curve_key)] = error

    if skipped:
        print(
            "export_ngect: WARNING skipping %d offered subarray(s) with no "
            "tabulated curve samples yet (awaiting campaign sweep): %s"
            % (len(skipped), ", ".join(skipped)),
            file=sys.stderr,
        )

    out: Dict[str, object] = {"_meta": _meta(
        rev=rev, skipped_subarrays=skipped, samples_csv=samples_csv,
        subarrays_csv=subarrays_csv, imaging=imaging,
        added_fields=_added_fields(entries))}
    out.update(entries)

    max_error = max(curve_errors.values()) if curve_errors else 0.0
    return out, SplineStats(max_relative_error=max_error, curve_errors=curve_errors)


def strip_to_legacy(data: Dict[str, object]) -> Dict[str, object]:
    """Only Stroh's six legacy fields per entry, and no ``_meta``."""
    return {
        key: {f: entry[f] for f in LEGACY_FIELDS}
        for key, entry in data.items()
        if key != "_meta"
    }


def build_campaign_export(rev: str) -> Tuple[CurveLibrary, Dict[str, object], SplineStats]:
    """Library + export dict for a released track campaign."""
    lib = CurveLibrary.for_config(rev, SIM_MODE)
    subs_csv, samp_csv = load_registry()[(rev, SIM_MODE)]
    data, stats = build_export(lib, rev=rev, samples_csv=samp_csv,
                               subarrays_csv=subs_csv)
    return lib, data, stats


def write_json(data: Dict[str, object], output_path: str) -> None:
    directory = os.path.dirname(os.path.abspath(output_path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(output_path, "w") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name.replace("+", "_"))


def write_qa_plots(lib: CurveLibrary, data: Dict[str, object], qa_dir: str) -> None:
    """Write one PNG per subarray; matplotlib is imported only here."""

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    os.makedirs(qa_dir, exist_ok=True)
    # `data` omits any offered subarray build_export skipped for lack of
    # tabulated samples (see build_export) -- plot only what was exported.
    for name in lib.names():
        key = export_key(lib.subarrays[name])
        if key not in data:
            continue
        curve_keys = [CURVE_POINT_SOURCE]
        if "spline_params" + IMG_SUFFIX in data[key]:
            curve_keys.append(CURVE_IMAGING)
        fig, axes = plt.subplots(len(curve_keys), 1,
                                 figsize=(7.0, 3.1 * len(curve_keys) + 0.0),
                                 sharex=False, squeeze=False)
        axes = axes[:, 0]
        for ax, curve_key in zip(axes, curve_keys):
            curve = build_export_curve(lib, name, curve_key)
            curve_json = curve_fields(data[key], curve_key)
            c, x = curve_json["spline_params"]
            spline = PPoly(np.asarray(c, dtype=float), np.asarray(x, dtype=float))
            domain = curve_json["domain_log10_theta_mas"]
            in_domain = (
                (curve.log10_theta_mas >= domain[0] - 1e-12)
                & (curve.log10_theta_mas <= domain[1] + 1e-12)
            )
            theta = 10 ** curve.log10_theta_mas
            ax.plot(theta, curve.eta, "-", linewidth=1.4, label="engine")
            ax.plot(
                theta[in_domain],
                spline(curve.log10_theta_mas[in_domain]),
                "--",
                linewidth=1.2,
                label="PCHIP",
            )
            knots = np.asarray(x, dtype=float)
            ax.plot(10 ** knots, spline(knots), "o", markersize=3.0, label="knots")
            ax.set_xscale("log")
            ax.set_ylabel("eta")
            ax.set_title("%s %s" % (name, curve_key))
            ax.grid(True, which="both", alpha=0.25)
        axes[-1].set_xlabel("theta (mas)")
        axes[0].legend(loc="best", fontsize="small")
        fig.tight_layout()
        fig.savefig(os.path.join(qa_dir, _safe_name(name) + ".png"), dpi=140)
        plt.close(fig)


def export(rev: str = "revF", output_path: Optional[str] = None,
           qa_dir: Optional[str] = None, legacy_only: bool = False) -> SplineStats:
    """Export one campaign to ``output_path`` (default: sa_select/data/)."""
    lib, data, stats = build_campaign_export(rev)
    output_path = output_path or default_output_path(rev)
    write_json(strip_to_legacy(data) if legacy_only else data, output_path)
    if qa_dir:
        write_qa_plots(lib, data, qa_dir)
    return stats


def export_all(output_dir: str = DEFAULT_OUTPUT_DIR, qa_dir: Optional[str] = None,
               legacy_only: bool = False,
               revs: Optional[Sequence[str]] = None) -> Dict[str, SplineStats]:
    """Export the released track campaigns (or ``revs``) into ``output_dir``."""
    out: Dict[str, SplineStats] = {}
    for rev in (revs or list(RELEASED_TRACK_CAMPAIGNS)):
        out[rev] = export(
            rev, default_output_path(rev, output_dir),
            qa_dir=os.path.join(qa_dir, rev) if qa_dir else None,
            legacy_only=legacy_only)
    return out


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, SplineStats]:
    parser = argparse.ArgumentParser(
        description="Export ngECT PPoly curves for the released 4 h track "
                    "campaigns (Rev F, Rev D, Rev C.01).")
    parser.add_argument("--rev", choices=list(RELEASED_TRACK_CAMPAIGNS),
                        default=None, help="export only this campaign")
    parser.add_argument("--output-dir", default=None,
                        help="directory for the output files (default sa_select/data)")
    parser.add_argument("-o", "--output", default=None,
                        help="output JSON path (requires --rev)")
    parser.add_argument("--legacy-only", action="store_true",
                        help="write only Stroh's six legacy fields per entry, "
                             "no _meta (requires --output-dir or -o, so the "
                             "full files are not overwritten)")
    parser.add_argument("--qa-dir", default=None,
                        help="optional directory for per-subarray QA PNG plots")
    args = parser.parse_args(argv)
    if args.output and not args.rev:
        parser.error("-o/--output requires --rev")
    if args.legacy_only and not (args.output or args.output_dir):
        parser.error("--legacy-only requires --output-dir or -o")
    if args.output:
        return {args.rev: export(args.rev, args.output, qa_dir=args.qa_dir,
                                 legacy_only=args.legacy_only)}
    return export_all(args.output_dir or DEFAULT_OUTPUT_DIR, qa_dir=args.qa_dir,
                      legacy_only=args.legacy_only,
                      revs=[args.rev] if args.rev else None)


if __name__ == "__main__":
    main()
