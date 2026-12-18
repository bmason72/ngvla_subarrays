# ngECT subarray JSON files

Status: active, 18 Dec 2026.  Generator: `sa_select/export_ngect.py`.

## Files

One file per released 4 h track campaign, in `sa_select/data/`:

| File | Campaign | Imaging curve |
|---|---|---|
| `ngect_subarray_data_revf_track.json` | Rev F | yes (`*_img` fields) |
| `ngect_subarray_data_revd_track.json` | Rev D | no (point source only) |
| `ngect_subarray_data_revc_track.json` | Rev C.01 | no (point source only) |

The campaign list is `RELEASED_TRACK_CAMPAIGNS` in `export_ngect.py`; it mirrors
the release scope in `docs/plans/WRAPUP.md` item 1 (`RELEASE_COMBOS` in
`curvegen/make_report.py`).  Snapshot and MFS campaigns are not exported.

The files are readable by code written for Michael Stroh's
`subarray_data.json` (e.g. `ngvla-sensitivity-calculator/ngVLA_sensitivity_calculator.py`):
look up an entry, then `PPoly(*entry['spline_params'])` when
`entry['spline_type'] == 'cubic'`.  The x axis is log10(theta in mas), y is eta.

## Fields

All added fields are flat (top level of the entry) and removable.  A top-level
`_meta` entry (not a subarray) records provenance and conventions.

| Field | Meaning | Units | Revs |
|---|---|---|---|
| `b_min`, `b_max` | shortest / longest baseline, from the campaign `subarrays*.csv` | m | all (legacy) |
| `N_ant` | antennas in the subarray | count | all (legacy) |
| `theta_nat_30_GHz` | natural-weight untapered beam at 30 GHz (geometric-mean FWHM) | mas | all (legacy) |
| `spline_type` | always `"cubic"` | | all (legacy) |
| `spline_params` | `[c, x]` for `scipy.interpolate.PPoly`; the point-source curve | x: log10 mas | all (legacy) |
| `sa_name` | our subarray name (the key may differ) | | all |
| `beam_convention` | `geometric_mean_fwhm_mas` | | all |
| `beam_cap_arcsec_30ghz` | beam cap, only where one is set | arcsec at 30 GHz | all |
| `spline_method`, `domain_log10_theta_mas`, `eta_min`, `eta_max`, `n_knots`, `dropped_spans_log10_theta_mas`, `selection_policy` | metadata of the point-source curve | | all |
| `spline_type_img`, `spline_params_img`, `spline_method_img`, `domain_log10_theta_mas_img`, `eta_min_img`, `eta_max_img`, `n_knots_img`, `dropped_spans_log10_theta_mas_img`, `selection_policy_img` | the imaging (skirt <= 0.10) curve, same meanings | | Rev F only |

`_meta.legacy_fields` lists the six legacy names and `_meta.added_fields` lists
exactly the non-legacy per-entry names present in that file.

## Key naming

Top-level key = `calc_name` from the subarrays CSV if non-empty (for example
core+spiral -> `spiral+core`); otherwise Stroh's name where one exists
(core-inner -> `coreInner`, spiral+core-outer -> `spiral+outerCore`,
mid+spiral+core-outer -> `mid+spiral+outerCore`); otherwise our name.  Two
subarrays mapping to the same key raise an error.  Our own name is always in
`sa_name`.

## Conventions and differences from Stroh's file

- Theta is the geometric-mean FWHM; Stroh's table used the quadrature sum of the
  beam axes, about sqrt(2) larger for near-circular beams
  (`docs/architecture/mstroh_comparison.md`, finding 1).
- `b_min`/`b_max` are 3-D |B| from the `.cfg` files.  This convention is pending
  confirmation against the official Rev F configuration document.  How Stroh's
  values were derived is unverified.
- Spline x is log10(theta_mas) as in Stroh's; the spline is a PCHIP converted
  to PPoly, with adaptive knots so the dense-grid relative error stays < 0.9%.
- Splines are only valid inside `domain_log10_theta_mas` (Stroh's file has
  no such field); dropped spans mark gaps removed from the curve.
- Imaging fields are in Rev F only, and some capped arrays use a relaxed
  fallback (`selection_policy_img`).

## Stripping to Stroh's six fields

```python
from sa_select.export_ngect import strip_to_legacy
legacy = strip_to_legacy(data)     # six fields per entry, no _meta
```

or write stripped files with the CLI (a destination is required so the full
files are not overwritten):

```
python3 -m sa_select.export_ngect --legacy-only --output-dir /some/dir
```

## Regenerating

```
python3 -m sa_select.export_ngect               # all three, into sa_select/data/
python3 -m sa_select.export_ngect --rev revD    # one campaign
```

Add `--qa-dir DIR` for per-subarray QA plots.  Regenerate the Rev F file after
the A17 polish-refine campaign lands (and whenever curve data changes).

## Open questions (ACTION_ITEMS A21)

- Extra fields are ignored by ordinary JSON readers (Python `json`, JS
  `JSON.parse`, code that reads `entry['b_min']`).  They break strict
  validators, `Dataclass(**entry)`, and code that iterates the top-level keys
  as subarray names (it would list `_meta`).  The production ngECT loader isn't
  in this repo; if any of these apply, ship the `--legacy-only` files.
- Beam convention: if ngECT compares a user resolution against the spline axis
  assuming Stroh's quadrature-sum theta, our curves shift by about 0.15 dex.
- Rev C `long`: the point-source spline's domain starts at 2.2 mas, but the
  natural beam is 0.28 mas (dropped span 0.26-1.45 mas).  A reader that ignores
  `domain_log10_theta_mas` extrapolates there.

## Proposed: download button (ACTION_ITEMS A22)

The web calculator's point-source and imaging s0 = 0.10 curves are the same
`Envelope.curve(grid_dex=0.01, max_res=cap)` points these splines are fitted
to (`curvegen/make_report.build_curve` and `build_export_curve`).  The natural
implementation: `make_report` calls the exporter per release campaign at build
time and embeds the result, and the button saves it.  To settle first:
- skirt setpoints: the page offers 0.05/0.10/0.15/0.20; the file has 0.10;
- relaxed imaging points are shown on the page but dropped from the spline;
- the page takes the minimum eta within ± the beam margin, whereas a spline is
  evaluated at one point (document, not a bug);
- add a test that compares the embedded JSON with the page's curve data, which
  nothing does today.

