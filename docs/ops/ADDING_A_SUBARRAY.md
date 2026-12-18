# Adding a subarray to a campaign

Checklist for adding a new subarray (component combination, e.g.
`spiral+5`) to a Rev F/D/C campaign. Written after the 24 Sep 2026 bug:
`spiral+5`/`spiral+10`/`mid+spiral+5`/`mid+spiral+10` were added to
`make_report.ORDER` but not to `report_template.html`'s `SLOT` map, so an
unguarded `SLOT[name].slice(3)` threw and silently blanked every chart
(`docs/worklog/spiral-plus.md`, 24 Sep 2026). That specific failure is now
caught by `tests/test_report_slots.py`, but "add the name to one list,
forget the others" recurs across this pipeline -- work this list in order.

Worked example: commit `892da6c` and
`docs/plans/spiral-plus-campaign-plan.md` (tasks S1-S7).

## 1. Define the subarray (geometry / config) -- required

- `curvegen/config.py`, `_SUBARRAYS[REV]` (~line 210): add
  `"<name>": [<component tokens>]`. Tokens are `.cfg` keys (`core`,
  `spiral`, `mid`, `long`) or pseudo-components resolved in
  `build_configs.py` (`core-inner`, `core-outer`, `core-spiral+5/10`). A
  genuinely new antenna subset needs a new resolver there (see
  `spiral_plus_core_lines`), wired into `build_all()`'s dispatch **and**
  `curvegen/build_baseline_data.py`'s `_EXTRACT`/`lines()` helper -- both
  must agree or `build_baseline_data.py` raises.
- Decide whether the name joins `MFS_SUBARRAYS` (`config.py:276`) and/or
  the legacy (effectively dead, per campaign-plan fact 1) `RUN_SET`, or is
  left "defined only".
- `curvegen/config.py`, `_IMSIZE[REV]` (~line 285): add an entry (mirror a
  subarray of similar `b_max`) -- a miss is a `KeyError` mid-sweep unless
  step 4 catches it first.
- Verify: `python3 curvegen/build_configs.py` builds the new cfg; from
  `curvegen/`, `NGVLA_REV=<rev> python3 -c "from config import SUBARRAYS,
  IMSIZE; print(SUBARRAYS['<name>'], IMSIZE['<name>'])"`.

## 2. Beam cap -- only if heterogeneous / long-baseline

- `curvegen/config.py`, `_BEAM_CAP_DEFAULT` (~line 370, revF/track only)
  and `CAP_REFERENCE[REV]` (~line 392): only if components differ greatly
  in native resolution, cap at the coarsest contained subarray's measured
  natural beam (or a `CAP_REFERENCE` entry so `fill_beam_caps.py` measures
  it). Leaving it uncapped by analogy to a similar subarray needs
  bmason's sign-off (see D15) and a post-hoc check of the delivered curve
  for a long flat high-eta coarse-taper tail.
- Non-default `(rev, sim_mode)`: leave `beam_cap_arcsec_30ghz` blank in
  the metadata CSV (step 3) -- `fill_beam_caps.py` writes it after seeds.
- If the subarray contains `long` (or another config with spurious short
  internal baselines), add a `config._MIN_UVRANGE[REV]` entry (~line 470)
  matching a filtered sibling's cut, and use the filtered `b_min` in step
  3 -- see `filter_spurious_shorts` in `artifacts/saUtil.py`.
- Verify: absent from `_BEAM_CAP_DEFAULT`/`CAP_REFERENCE` if deliberately
  uncapped, present with the right value/reference otherwise.

## 3. Metadata + selection data -- required

- `sa_select/data/subarrays.csv` (revF/track; hand-maintained,
  `build_subarrays_csv.py` refuses to touch it) or the combo's own
  `subarrays_<rev>_<sim_mode>[_<band>].csv`: append a row with `n_ant`,
  `b_min_m`, `b_max_m` **computed from the built cfgs**, `las_coeff` 0.80
  (memo 67) with the standard note, `beam_cap_arcsec_30ghz` blank unless
  measured, `calc_name` blank unless a real memo-96 pkl key matches. This
  file (via `config_registry.csv`) is the actual offered set --
  `campaign_tasks._offered` reads it, not `config.RUN_SET`.
- `sa_select/sensitivity.py`, `_DONOR_N_ANT` (~line 45): add `"<name>":
  <computed n_ant>` unless `calc_name` names a real calculator key --
  `_resolve_calc_name` raises `ValueError` on an unknown name (fact 4),
  never a silently wrong number.
- Regenerate `sa_select/data/baseline_geometry.json.gz`:
  `python3 curvegen/build_baseline_data.py` -- required for
  `efficient`/`performance` ranking. It cross-checks names against the
  metadata CSV via `config_registry.csv` and raises if the pseudo-
  component isn't wired per step 1.
- Verify: `git diff --stat` shows the gz changed; confirm additive (other
  subarrays unchanged) by diffing decompressed JSON before/after.

## 4. Fail-closed preflight -- should already hold, confirm

`curvegen/campaign_tasks.py:_check_buildable` (called from `groups()`)
exits before any node is allocated if the name is missing from
`config.SUBARRAYS`/`IMSIZE`. Verify: `cd curvegen && python3
campaign_tasks.py groups` (no CASA) lists the new subarray correctly.

## 5. Campaign run -- bmason launches; agents prepare command lines only

- Backfilling an already-released combo: `submit_campaign.sh --subarrays
  "name1 name2 ..."` (D14) exports `NGVLA_SUBARRAYS`/`_N` so a propagation
  failure aborts rather than silently sweeping everything. See
  `docs/ops/RUN_CAMPAIGNS.md`'s spiral+5/+10 entry for the invocation.
- Prep gate: read seed beams from `curvegen/results/*.csv` (natural and
  robust=-2; the prep log doesn't print them) -- new subarray's beam
  should sit sensibly relative to its nearest reference (axial ratio too).
- `collect.py` is deliberately **not** subset by `NGVLA_SUBARRAYS` -- it
  always rewrites the whole routed CSV from every result file on disk
  (`collect.py:193`); restricting it would drop released subarrays.

## 6. Harvest / S7 checks -- required once data lands

- Confirm zero failed/skipped points, no unresolved refine defects.
- Acceptance test for isolation: archive the routed curves CSV *before*
  launching, diff after collect -- only added lines, each naming a new
  subarray.
- Inspect the new curve(s) for the step-2 cap risk (long flat high-eta
  coarse tail).
- Regenerate the ngECT JSON files `sa_select/data/ngect_subarray_data_<rev>_track.json`
  (schema: `docs/architecture/ngect-json-schema.md`):
  `python3 -m sa_select.export_ngect` -- tolerates offered-but-unmeasured
  subarrays (skips, warns, records in `_meta.skipped_subarrays`), but
  raises if a subarray has samples with no natural-weight anchor
  (`export_ngect.py:build_subarray_entry`).
- Update tests whose expectations depend on the offered set:
  `tests/test_export_ngect.py`'s dataless-subarrays test, and
  `tests/test_baseline_ranking.py::test_acceptance_core_spiral_mid_each_rank_first_under_efficient`
  (can flip when a new subarray outranks an existing one -- a science
  result for bmason to judge, not a bug).

## 7. Report + release -- required

- `curvegen/make_report.py`, `ORDER` (~line 48): append the name.
- `curvegen/report_template.html`: add the name to the JS `SLOT` map and
  `--s-<slug>` colours in **all four** theme blocks (default `:root`,
  `prefers-color-scheme: dark`, `[data-theme=light]`, `[data-theme=dark]`)
  -- the step the 24 Sep bug skipped. Colours come from
  `curvegen/assign_series_colors.py` (orders offered subarrays by
  untapered natural-weight resolution, assigns colours so neighbours are
  maximally distinct): add the subarray to its input, rerun it, paste the
  output into `SLOT` and the four theme blocks.
- Verify: `python3 -m unittest tests.test_report_slots` -- every `ORDER`
  name has a `SLOT` entry, every colour is in all four blocks, no bare
  `SLOT[name].` dereference.
- If in `make_report.RELEASE_COMBOS` (`revF_track`, `revD_track`,
  `revC_track`), rebuild both: `make_report.py --combined
  reports/ngvla-curves.html` and `--combined --release
  reports/ngvla-curves-release.html`.
- Render check: `/work2/10240/bmason72/stampede3/runjs_fast.py <html>
  [combo]` (quickjs stub DOM) -- every `renderAll` step prints `ok`. This
  is what would have caught the 24 Sep bug pre-release.

## 8. Docs / memo

- Memo `memo/ngvla_sa_selection.tex`, `tab:subarrays` (~line 150): add a row
  with `N_ant`, `b_min`, `b_max` (from the built cfgs, as in step 3) and the
  native beam (natural-weight, untapered row of
  `sa_select/data/revf_curves.csv`). Missed for spiral+N in the 21 Sep harvest.
- Update the "N offered" count in the table caption and in the scope sentence
  (~line 58, "the eighteen offered ... subarrays"), plus any prose that lists
  subarrays (~line 827) and cap/donor/uvrange caveats.
- Regenerate `memo/figs/` (`make_figs.py` builds from `make_report.ORDER`) and
  update the figure-caption counts (e.g. "14 curves").
- Recompile the memo; check it is clean.
- Append a dated entry to the relevant `docs/worklog/<feature>.md`, and if
  release scope changes, `docs/plans/PLAN-session-log.md` and
  `docs/ACTION_ITEMS.md`.
- Only if `feature/curve-limits` has merged by then: add an entry to
  `sa_select/data/curve_limits.csv`, or confirm "no override" is correct.

## Pointers to this file

`CLAUDE.md` (Repository layout), `docs/INDEX.md`,
`docs/ops/RUN_CAMPAIGNS.md` (near `--subarrays`), and code comments above
`curvegen/config.py`'s `_SUBARRAYS` and `curvegen/make_report.py`'s `ORDER`.
