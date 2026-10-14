# spiral+5 / spiral+10 (Rev F)

Spec: `docs/plans/spiral-plus-subarrays-spec.md`. Worktree
`/work2/10240/bmason72/stampede3/ngvla_wt_spiral`, branch `feature/spiral-plus`.
Merged to `main` 21 Sep 2026 (D13); S7 curves committed 1 Oct (001dadc).
Status as of 14 Oct 2026: A17 polish refine ready for bmason to launch; A18 test
fixes done (suite 521 OK).  The "Current status" block below is the 7-21 Sep build state.

## Current status

- **Built:** `curvegen/make_spiral_plus.py` (selection rule + CSV + figure),
  `spiral+5`/`spiral+10` added to `curvegen/config.py`'s Rev F `_SUBARRAYS`
  dict (defined only -- absent from `MFS_SUBARRAYS`/`RUN_SET`), a
  `core-spiral+5`/`core-spiral+10` pseudo-component in `curvegen/build_configs.py`
  resolved by antenna name against the cached selection CSV, metadata rows
  added to the three `subarrays_revf_*.csv` files, tests in
  `tests/test_spiral_plus.py`, figure at
  `docs/figures/spiral_plus_selection.png`.
- **Run:** nothing simulated (out of scope; CASA-free deliverable).
- **Tests:** `casapy -m unittest discover -s tests -t .` from the worktree
  root: 433 tests, OK (1 unrelated skip), ~59 s.
- **Decisions needed:** none. bmason confirmed the selection 7 Sep 2026 (D11):
  "spiral+5,10 look good"; re-approved 21 Sep 2026 after reviewing
  `docs/figures/spiral_plus_selection.png`.
- **Next actions:** none pending for this piece; merged to `main` 21 Sep 2026.

## Assumption (confirmed by bmason, 7 Sep 2026, D11; re-approved 21 Sep 2026)

"Closest (radially, from the core center)" was implemented as: work in a
local East-North tangent plane centred on the core centroid (114-antenna
mean), and for each arm take the core antenna with the smallest **tangent-
plane (2-D East/North) distance** to the arm's current tip -- not 3-D
distance, and not a purely radial (|r_antenna - r_tip|) comparison. For the
+10 pass, the arm's tip is advanced to the antenna chosen for +5, and the
next-closest *unselected* core antenna to that new tip is chosen. Arms are
processed in a..e order; an antenna, once chosen (by any arm, either pass),
is unavailable afterward. See the figure for a visual check: spiral radii
increase monotonically outward along each arm's station numbering, and core
radii top out under 5 km (both asserted in tests as an ENU-conversion sanity
check).

## Selection table (`sa_select/data/spiral_plus_selection.csv`)

| set | arm | tip | chosen | distance_m | r_antenna_m | r_tip_m | az_diff_deg |
| --- | --- | --- | --- | --- | --- | --- | --- |
| +5  | spa | spa001 | cor060 | 543.93 | 2160.50 | 2550.80 | 9.26 |
| +5  | spb | spb001 | cor064 | 601.92 | 1857.78 | 2388.89 | 7.71 |
| +5  | spc | spc001 | cor059 | 580.92 | 2170.51 | 2564.81 | 10.37 |
| +5  | spd | spd001 | cor078 | 437.62 | 2123.99 | 2461.15 | 7.00 |
| +5  | spe | spe001 | cor062 | 403.86 | 2059.03 | 2392.79 | 5.87 |
| +10 | spa | cor060 | cor080 | 312.85 | 1990.19 | 2160.50 | 7.26 |
| +10 | spb | cor064 | cor082 | 359.61 | 1531.82 | 1857.78 | 5.16 |
| +10 | spc | cor059 | cor068 | 375.33 | 1960.86 | 2170.51 | 8.65 |
| +10 | spd | cor078 | cor109 | 299.79 | 1894.67 | 2123.99 | 5.52 |
| +10 | spe | cor062 | cor102 | 287.52 | 1814.63 | 2059.03 | 4.49 |

spiral+5 = 54 spiral + {cor060, cor064, cor059, cor078, cor062} = 59 antennas.
spiral+10 = spiral+5 + {cor080, cor082, cor068, cor109, cor102} = 64 antennas.

## Log

### 2026-09-07

- Read the spec, `CLAUDE.md`, `curvegen/config.py` (lines ~150-320) and
  `curvegen/build_configs.py` to find the composition mechanism: `_SUBARRAYS`
  maps a subarray name to a list of "component" tokens; most tokens are cfg
  keys (`core`, `spiral`, `mid`, `long`) but `core-inner`/`core-outer` are
  precedents for a computed *named subset* of the core cfg (innermost/outer
  57 by 3-D radius from centroid, resolved in `build_configs.py`).
- Extended that precedent with `core-spiral+5`/`core-spiral+10`: pseudo-
  components resolved by exact antenna name against
  `sa_select/data/spiral_plus_selection.csv` (new
  `spiral_plus_core_lines()` in `build_configs.py`). `+10` reads both
  `+5` and `+10` tagged rows (10 names total), so spiral+10 already contains
  spiral+5's antennas without re-deriving them.
- `curvegen/make_spiral_plus.py`: reads the two Rev F cfgs (geocentric ECEF
  XYZ), converts to a local ENU tangent plane centred on the 114-antenna core
  centroid (WGS84 geodetic lat/lon of the centroid via a 5-iteration Bowring
  solve, then the standard ECEF->ENU rotation), computes radii, finds each
  arm's innermost spiral station by name-prefix (`spa`..`spe`), and runs the
  two nearest-unselected-core-antenna passes described above. Verified core
  radii top out at ~2.2 km (asserted `< 5000 m` in the script and in
  `tests/test_spiral_plus.py`) and that spiral radii increase outward along
  each arm's station numbering -- both fail loudly if the ENU conversion is
  wrong.
- `_SUBARRAYS["revF"]` (config.py) gained `"spiral+5": ["spiral",
  "core-spiral+5"]` and `"spiral+10": ["spiral", "core-spiral+10"]`,
  purely additive (`git diff` confirms every pre-existing line untouched);
  `MFS_SUBARRAYS` and `RUN_SET` were NOT touched, so the two new subarrays
  are "defined" (importable, buildable) but not in any offered/run set --
  matches the CSVs' existing precedent for seed-only entries like
  `core-outer`.
- Metadata rows appended (not regenerated) to `subarrays_revf_snapshot.csv`,
  `subarrays_revf_mfs_band4_snapshot.csv`, `subarrays_revf_mfs_band4_track.csv`
  (glob `subarrays_revf_*.csv` from the spec). `subarrays.csv` (the
  authoritative revF/track default, hand-maintained and explicitly protected
  by `build_subarrays_csv.py`) was left untouched -- it does not match the
  spec's named glob and there is no defined/offered status column to mark
  these entries against, so the CSV membership itself is the scoping
  mechanism. `n_ant`/`b_min_m`/`b_max_m` computed the same way
  `build_subarrays_csv.py` does (pairwise baseline stats over the raw
  antenna positions, no spurious-short filter -- spiral+5/10 have none of
  LONG's pathology); `calc_name` and beam-cap columns left blank, matching
  the pattern for other unmeasured/uncalibrated additions
  (`spiral+core-outer` etc.). `components` column follows the existing
  `"+".join(SUBARRAYS[name])` convention:
  `spiral+core-spiral+5` / `spiral+core-spiral+10`.
- Figure: `docs/figures/spiral_plus_selection.png` (matplotlib Agg, two
  panels: full array and a zoom on the core edge/spiral tips). Core in grey,
  each arm's innermost 4 spiral stations labelled and coloured, +5 picks as
  filled circles, +10 picks as open circles (same arm colour), solid arrows
  tip->+5 pick, dashed arrows +5 pick->+10 pick, equal aspect, km axes,
  legend, one-line title stating the rule.
- Tests: `tests/test_spiral_plus.py` (selection-rule invariants: exactly 5
  and 10 distinct choices, no repeats, all choices are core stations, +10
  superset of +5, one pick per arm per pass, ENU sanity checks; config
  membership: antenna counts 59/64, byte-identical pre-existing
  `_SUBARRAYS`, absence from `RUN_SET`/`MFS_SUBARRAYS` in both mono and MFS
  import modes; metadata: rows present/parse in the three touched CSVs with
  blank beam caps, absent from `subarrays.csv`). Also updated two
  pre-existing row-count assertions that the new rows changed:
  `tests/test_sa_select.py` (`("revF","snapshot")` count 14 -> 16) and
  `tests/test_mfs_campaign.py::test_mfs_metadata_keeps_native_caps_out_of_30ghz_field`
  (7 -> 9 rows per MFS band4 CSV).
- Full suite: `casapy -m unittest discover -s tests -t .` -> 433 tests, OK
  (1 skip, pre-existing/unrelated), ~59 s.
- Not committed (per task instructions); worktree diff is additive except
  for the two row-count assertions above.

### 2026-09-21 -- S0: merged to main, MFS latent bug fixed

- Task S0 of `docs/plans/spiral-plus-campaign-plan.md`. Committed in the
  worktree (`a49eaaa`) after two changes: reworded the "Decisions needed"
  line above (D11 confirmed 7 Sep, re-approved 21 Sep after
  `docs/figures/spiral_plus_selection.png`); and resolved the branch's
  latent MFS bug (fact 5 in the campaign plan) by removing the `spiral+5`/
  `spiral+10` rows the branch had added to
  `subarrays_revf_mfs_band4_snapshot.csv` and
  `subarrays_revf_mfs_band4_track.csv` -- those names were never added to
  `config.MFS_SUBARRAYS`, and MFS mode filters `config.SUBARRAYS`/`IMSIZE`
  to that set, so a future Band-4 run would have offered them and then hit
  a `KeyError`. Both files are now byte-identical to their pre-branch
  state. Reverted the associated row-count assertion in
  `tests/test_mfs_campaign.py` (9 -> 7). `subarrays_revf_snapshot.csv` (the
  mono snapshot combo) keeps its two new rows, per D12 (revF/track only).
- Merged to `main` with `git merge --no-ff` (`45d1782`). One conflict, in
  this file (`docs/worklog/spiral-plus.md` add/add): main already carried
  a stub reflecting the D11 confirmation from when the campaign plan was
  authored; merged it with the branch's 21 Sep re-approval note.
- Post-merge full suite caught a regression the merge itself introduced:
  `tests/test_spiral_plus.py::TestSpiralPlusMetadataRows.test_rows_present_and_parse`
  still asserted `spiral+5`/`spiral+10` rows in all three
  `subarrays_revf_*.csv` files, including the two MFS ones just emptied of
  those rows. Fixed on `main` (`644467f`): narrowed that test to the mono
  snapshot CSV and added `test_absent_from_mfs_band4_csvs` asserting the
  opposite for the two MFS CSVs.
- Full suite on `main` after both commits: `casapy -m unittest discover -s
  tests -t .` -> **483 tests, OK (1 unrelated skip), ~66 s.**
- `docs/ACTION_ITEMS.md` A4 reworded to cover `feature/curve-limits` only
  (spiral-plus merged, D13); `docs/plans/NEXT_AGENT.md` "Pending merges"
  updated to match, noting the expected `curvegen/make_report.py` conflict
  between `feature/curve-limits` and task S1's `ORDER` edit.
- Nothing else in `curvegen/`, `sa_select/`, or the data CSVs was touched
  beyond what's listed above. Next: task S1 (define the two `mid+spiral+N`
  combos and their metadata).

### 2026-09-21 (later) — S1 to S4 landed; ready for bmason to launch

Commit `892da6c`.  bmason approved the selection from
`docs/figures/spiral_plus_selection.png` and took decisions D12 to D15; the
plan is `docs/plans/spiral-plus-campaign-plan.md`.

Built (S1): `mid+spiral+5` / `mid+spiral+10` defined; all four given IMSIZE
entries (4096 for the two `spiral+N`, 8192 for the two `mid+spiral+N`);
`_DONOR_N_ANT` sensitivity anchors; four appended rows in the authoritative
`sa_select/data/subarrays.csv`; `ORDER` slots in the report; the packaged
`baseline_geometry.json.gz` regenerated (verified additive: revC and revD
byte-identical, revF gained exactly the four).  Geometry was computed from
the built cfgs and matched the plan's arithmetic exactly.

Built (S2/S3): `NGVLA_SUBARRAYS` restriction plus `--subarrays` on
`submit_campaign.sh`; fail-closed preflight in `campaign_tasks.groups()`
for offered-but-unbuildable/unsizeable subarrays.

Architect review found the restriction **failed open**: the value rides
inside Slurm's comma-delimited `--export` list, the natural CLI form puts
spaces in it, and a lost value read as "no restriction" — i.e. a full sweep
over the released subarrays, looking like a normal run.  Hardened: colon
normalization plus an `NGVLA_SUBARRAYS_N` companion count that aborts on
mismatch.

Also fixed: `export_ngect` could not tolerate an offered-but-unmeasured
subarray, which is the normal state between adding a metadata row and
finishing the campaign.  It now skips them, warns, and records them in
`_meta`; a subarray with samples but no natural anchor still raises.
Report build, selector and CLI were checked and already degrade sensibly
(the four come back infeasible with "no curve data tabulated").

S4 preflight (all verified by the architect):

| check | result |
| --- | --- |
| unrestricted `narray` (must be unchanged) | 6 |
| restricted `groups` | one task, all four (all light) |
| restricted `narray` / `seeds` | 1 / the four |
| companion count lost | aborts, exit 1 |
| unknown name | aborts, names the offender |
| caps | none of the four capped (D15) |
| full grid | 12 rows x 15 tapers = 180 points per subarray |

Suite: 518 tests, OK, 1 pre-existing unrelated skip.

**Next: bmason launches S5 (prep), checks the seed beams, then S6.**

### 2026-09-21 (evening) — campaign LAUNCHED; freeze active

**CAMPAIGN FREEZE IS ACTIVE** until collect 3524017 finishes and is checked.
Do not edit `curvegen/`, `sa_select/` or `sa_select/data/*.csv` on `main`;
each Slurm stage re-imports them from this checkout when it starts.  Code
work goes in a separate git worktree and merges afterwards.

bmason launched, 21 Sep 2026: **prep 3523968 -> sweep 3524014_0 ->
collect 3524017**, restricted to the four new subarrays via
`--subarrays` (D14), so the other fourteen subarrays' released curves cannot
be touched.  One sweep array task: all four are short-baseline, so they share
a node and run serially.

**Prep gate passed.** The prep log does not print the seed beams despite
telling you to inspect them; they were read from `curvegen/results/*.csv`
(natural and robust=-2 rows at taper 0):

| subarray | natural res | robust -2 res | axial ratio | natural skirt |
| --- | --- | --- | --- | --- |
| spiral | 0.0761" | 0.0612" | 1.12 | 0.088 |
| spiral+5 | 0.0803" | 0.0624" | 1.12 | 0.107 |
| spiral+10 | 0.0845" | 0.0633" | 1.12 | 0.126 |
| spiral+mid | 0.0111" | 0.0024" | 1.16 | 0.308 |
| mid+spiral+5 | 0.0122" | 0.0024" | 1.15 | 0.329 |
| mid+spiral+10 | 0.0131" | 0.0023" | 1.08 | 0.345 |

Each new subarray sits just coarser than its reference, five-to-ten is
monotonic, and the axial ratios track their references — the check that would
have caught a bad antenna selection.  Antenna counts were right in the build
(59/64/105/110), only the four were seeded, and the MSes (615 MB) landed on
`$WORK` through the `curvegen/ms` symlink, not in the home quota.

**First science finding, and it bears on the cap decision (D15).**  The added
antennas buy roughly a doubling of LAS and cost resolution and PSF quality:
5% resolution for five antennas, 11% for ten.  More pointed: spiral's
natural-weight skirt (0.088) is under the 0.10 imaging threshold but
spiral+10's (0.126) is above it, and spiral+5's (0.107) is marginal.  So
spiral+10 cannot be imaged at natural weighting under the default sculpting
criterion and its imaging curve must start away from natural.  D15 set no cap
by analogy to `spiral`; this is the first evidence these behave less like
`spiral` than that analogy assumed.  Re-examine when the curves land (S7).

Cosmetic, pre-existing, not a problem: every prep log since August opens with
`ModuleNotFoundError: No module named 'config'` from a status line that runs
before the module path is set.

**Next (S7, after collect):** confirm zero failed/skipped points and no
unresolved refine defects; run the D14 acceptance check (diff
`sa_select/data/revf_curves.csv` against its pre-run state — insertions only,
every added line naming one of the four); inspect the four curves for the D15
risk; regenerate `sa_select/data/ngect_subarray_data.json` (deliberately left
stale, since the four had no data); rebuild reports; commit data and docs.

### 2026-09-24 — report charts blank after the spiral+5/+10 harvest; fixed

**Symptom.** The rebuilt release and internal reports showed the header and
tiles but no charts: no eta-vs-resolution curves, no per-sample scatter plots,
no heatmaps, PSF panel, tables or calculator.

**Cause.** `curvegen/report_template.html` maps each subarray name to a colour
variable in a hand-kept `SLOT` table.  The four new subarrays were added to
`make_report.ORDER` but not to `SLOT`.  Most lookups fall back to grey, but the
LAS-line code in `curveChart` did `SLOT[name].slice(3)` unguarded, threw a
TypeError, and aborted `renderAll()` at `renderImagingChart`; every later
render step never ran.  The payload itself was complete and valid.

**Fix.** `SLOT` entries and `--s-*` colours for spiral+5, spiral+10,
mid+spiral+5, mid+spiral+10 in all four theme blocks; the LAS line now uses a
guarded `slotClass()` so a future missing entry cannot blank the page.  New
`tests/test_report_slots.py` checks every `ORDER` name has a `SLOT` entry,
every `SLOT` colour is defined in every theme block, and no bare
`SLOT[name].` dereference remains.

**Rebuilt.** `ngvla-curves-release.html` (57 MB) and `ngvla-curves.html`
(28 MB), 24 Sep 17:02-17:04.  The broken release page is kept at
`$SCRATCH/ngvla_report_backup/`.  `revF-track-curves.html` was not rebuilt.

**Verified.** Headless render check
(`/work2/10240/bmason72/stampede3/runjs_fast.py`, quickjs with a light DOM
stub, one combo at a time): every `renderAll` step passes for all three
release combos and all six internal-report combos; the backed-up broken page
fails at `renderImagingChart` and `renderPsChart` with the `slice` TypeError,
as diagnosed.

**Suite:** 521 tests, 2 failures, 1 pre-existing skip.  Both failures come
from the new S7 curve data (uncommitted `revf_curves.csv`), not the template:
`test_export_ngect...dataless_offered_subarrays...` assumes some offered
subarray still has no data (now none does -- test needs updating), and
`test_baseline_ranking...core_spiral_mid_each_rank_first_under_efficient`
now picks **spiral+5 over spiral** at spiral's own resolution.  The second is
a real ranking change for bmason to judge in S7.  Nothing committed.

### 2026-09-24 (later) — S7 checks 1-2; polish refine queued

bmason did S7 parts 3-4 (curve inspection, report rebuild).  Parts 1-2, checked by the
architect:

- **S7.1:** sweep log `sweep_3524014_0.log`: each of the four has 180 + 16 points ok,
  0 skipped, 0 beam-capped, 0 failed; no `REFINE FAILED`; collect log clean.  Refine ran
  at the default 60/3.  spiral+5/+10 had 0 defects.  mid+spiral+5 and mid+spiral+10 still
  had 1 defect in round 3; escalation classed them as bumps (3 and 4), with 0 confirmed
  discontinuities and 0 high-penalty ridges.  Worst in-band imaging steps are 0.20 and 0.16,
  under the 0.25 target.
- **S7.2 (D14 acceptance):** `git diff` of `sa_select/data/revf_curves.csv`: 727 lines
  added, 0 removed, all `sample_status=ok`, all naming the four (spiral+5 180,
  spiral+10 180, mid+spiral+5 183, mid+spiral+10 184).  **Passes.**

bmason sees a visible bump in at least one new imaging curve.  It is accepted for now,
with a polish refine (200/8, the 15 Jul polish convention) restricted to the four queued
as A17 in `docs/ACTION_ITEMS.md`.  After it lands: repeat the S7.2 diff (only the four's
lines change), regenerate `ngect_subarray_data.json`, rebuild the reports, and run the
render check.

Also started 24 Sep: `docs/ops/ADDING_A_SUBARRAY.md` checklist, and report colours
reassigned by `curvegen/assign_series_colors.py` (neighbours in natural-weight resolution
get the most distinct colours).  See the entries that follow.

### 2026-09-24 (evening) — add-a-subarray checklist; report colours reassigned

- **Checklist:** `docs/ops/ADDING_A_SUBARRAY.md` has eight sections, from config through
  the metadata CSVs, preflight, campaign, S7 harvest and report colours to the memo.  Pointers
  to it are in `CLAUDE.md` (Repository layout), `docs/INDEX.md`, `docs/ops/RUN_CAMPAIGNS.md`
  (at `--subarrays`), and comments above `config._SUBARRAYS` and `make_report.ORDER`.
- **Colours:** new `curvegen/assign_series_colors.py` (numpy only) reads each subarray's
  untapered natural-weight resolution from `revf_curves.csv`.  It assigns colours so pairs
  within 0.3 dex get the largest CIEDE2000 separation, taking the worse of the two themes,
  with a deuteranopia term, contrast >= 3:1 on page and surface backgrounds, and UI colours
  reserved.  Output is deterministic; `--check` verifies the template matches.  The smallest
  priority-pair dE rises from 6.7 (spiral+mid vs mid+spiral+5) to 17.3 (main vs core+mid,
  which is not rendered).  Swatch figure: `docs/figures/series_colors.png`.  Known
  weakness: five olive/mustard hues and a near-duplicate purple pair (core, long), all
  >= 0.5 dex apart.  Reports rebuilt 18:14-18:15; render check passes for all 9 combos;
  `test_report_slots` passes.

### 2026-10-01 — S7 closed; data and report fix committed

- **S7.2 re-checked by the architect.** The `revf_curves.csv` diff is still 727
  lines added, 0 removed, all for the four.
- **Export check.** `ngect_subarray_data.json` also changes existing subarrays'
  splines (e.g. long's point-source eta_max goes from 3.52 to 7.06). That is
  expected: the committed export dated from 10 Jul and predates the Aug-Sep
  CSV commits. A fresh `python -m sa_select.export_ngect` run from the current
  CSV is byte-identical to the working copy.
- **bmason's decisions:**
  - **D16:** no beam cap for spiral+10 (D15 stands).
  - **D17:** spiral+5 outranking spiral under the efficient heuristic is
    almost certainly valid.
- **Deferred to A18:** updating the two tests the new data broke.
- **Committed:** the report-chart fix, the colour reassignment and checklist,
  then the S7 data and docs. The freeze is lifted, and A17 (polish refine) is
  ready for bmason to launch.

