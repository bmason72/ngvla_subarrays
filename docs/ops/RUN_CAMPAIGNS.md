# Campaign run sheet (copy-paste, one command per step)

## spiral+5/+10 backfill (revF / track) — RUNNING (launched 21 Sep 2026)

**CAMPAIGN FREEZE IS ACTIVE.**  Do not edit `curvegen/`, `sa_select/` or
`sa_select/data/*.csv` on `main` until collect 3524017 has finished and been
checked — each Slurm stage re-imports them from this checkout when it starts.
Code work goes in a separate git worktree and merges afterwards.

bmason launched 21 Sep 2026: prep 3523968 (exit 0, seed beams checked and
clean) -> sweep 3524014_0 -> collect 3524017.  Restricted to the four new
subarrays, so the released curves for the other fourteen cannot be touched
(decision D14).  Plan and harvest steps: `docs/plans/spiral-plus-campaign-plan.md`
(tasks S5 to S7); rolling status `docs/worklog/spiral-plus.md`.

```bash
# what was launched (prep first, gate on the seed beams, then the rest)
# adding a brand-new subarray name (not just restricting a run to existing
# ones)? see docs/ops/ADDING_A_SUBARRAY.md first -- --subarrays here only
# restricts an already-defined/offered set, it does not define one.
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_campaign.sh \
  revF track --prep-only \
  --subarrays "spiral+5 spiral+10 mid+spiral+5 mid+spiral+10" \
  --time 48:00:00
# then the sweep/collect lines --prep-only prints (they carry the dependency
# and the array size; the restricted run is a single array task)

squeue -u bmason72 -o "%.18i %.22j %.10T %.12M %.6D %R"
```

The prep log does NOT print the seed beams despite saying "inspect the seed
beams above" — read them out of `curvegen/results/<name>.csv` (the natural
and robust=-2 rows at taper 0).


## MFS snapshot production run (Band 4 internal key) — COMPLETE (harvested 8 Sep 2026)

Launched by bmason 7 Sep 2026 ~12:15 CDT (prep 3475087 -> sweep 3475088 ->
collect 3475089); all three jobs exit 0, harvested 8 Sep (0 failures, refine
found 0 defects, 419 tests green — see `docs/worklog/mfs-campaigns.md` 8 Sep).
The command below is kept for reference and for future combos; no relaunch is
needed for this combo.

No campaign freeze was active when this section was written; one IS active
now (see the top of this file).  The rule: while a
campaign stage IS queued or running, do not edit `curvegen/`, `sa_select/`, or
`sa_select/data/*.csv` on `main` — each Slurm stage re-imports them from this
checkout when it starts, so code work goes in a separate git worktree and
merges after collect has finished and been checked.  Live freeze window (when
one is active): `docs/worklog/mfs-campaigns.md`.

Built and tested (sonnet worker, 6 Sep 2026; spec
`docs/plans/mfs-snapshot-production-spec.md`): the standard mono-style
campaign chain (`submit_campaign.sh` prep -> sweep -> refine -> collect)
now runs for revF / snapshot / band4 at nchan 32, both curve types (imaging
and point-source), 7 subarrays, on a denser 21-value robust grid (step 0.2
vs. the mono 0.4). This supersedes the "not yet adapted" note that used to
be here. bmason launches; agents prepare command lines only.

```bash
# production chain: prep -> sweep (21-robust full grid) -> refine (200/8,
# the mono polish settings -- snapshot points are cheap) -> collect + report.
# --mode mfs selects the registered broadband fixed-window campaign for this
# rev/sim_mode: submit_campaign.sh looks up the (single) MFS band registered
# for revF/snapshot in config_registry.csv (band4) and sets NGVLA_BAND from
# it; nchan (32), the window, correlations, robust step and curve types are
# all read from that registry row.  --mode 1chan or no --mode flag is the
# single-channel 30 GHz campaign (config.MFS false).  The band key is
# internal -- it never appears on the command line.
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_campaign.sh \
  revF snapshot --mode mfs \
  --refine-budget 200 --refine-rounds 8 --time 24:00:00

# CASA-free preflight (no Slurm, no tclean): confirms the grid/curve-types/
# paths the chain will use before submitting anything.
cd /home1/10240/bmason72/Code/ngvla_subarrays/curvegen
NGVLA_REV=revF NGVLA_SIM_MODE=snapshot NGVLA_BAND=band4 \
  casapy -c "import config as c; print(c.NCHAN, c.ROBUST_STEP, len(c.ROBUST_LIST), c.CURVE_TYPES, c.RESULTS_DIR, c.MS_DIR)"
# expect: 32 0.2 21 both .../results-revF_snapshot_band4 .../ms-revF_snapshot_band4

# Monitor
squeue -u bmason72 -o "%.18i %.22j %.10T %.12M %.6D %R"
```

Expected outputs:

- Results CSV: `sa_select/data/revf_snapshot_band4_curves.csv` (registry
  `samples_csv` for the `revF/snapshot/band4` row).
- Per-combo report: `curvegen/reports/revF-snapshot-band4-curves.html`
  (campaign_collect.sbatch now suffixes the band onto the report filename so
  it cannot collide with the mono `revF-snapshot-curves.html` -- a genuine
  collision found and fixed this session, `curvegen/campaign_collect.sbatch`).
- Combined report rebuild: `curvegen/reports/ngvla-curves.html` (campaign
  dropdown gains a "Rev F — MFS snapshot" entry, sorted after the mono
  views; internal payload key `revF_snapshot_band4`).

Harvest checklist:

1. Prep job exit code 0; eyeball `prep_<JOBID>.log` seed beams (QA gate).
2. Sweep array all exit 0 (`sacct -j <sweep_jobid>`); `sweep_<A>_<a>.log`
   shows the 21-robust grid running per subarray.  NB `campaign_tasks.py
   narray` is 1 for this combo: none of the 7 subarrays has baselines over
   2600 km, so all 7 share one grouped sweep node (bmason's 8 Jul rule), and
   `--array=0-0` is expected, not a bug.
3. `grep -c "REFINE FAILED" sweep_<A>_*.log` should be 0 (non-blocking, but
   worth checking); grep for refine round summaries ("round N: X jumps").
4. `casapy curvegen/fill_beam_caps.py --verify` exits 0 (also runs inside
   sweep as a preflight; re-run manually if in doubt).
5. Full test suite green: `casapy -m unittest discover -s tests -t .` from
   the repo root.
5a. PSF export landed under the band-qualified key:
   `ls curvegen/reports/psf/<rev>_<sim_mode>[_<band>]/` — for a band-tagged
   combo this must be a NEW directory (e.g. `revF_snapshot_band4/`), never a
   write into the mono combo's `revF_snapshot/` (a band-blind export
   silently clobbers those files; see docs/plans/PLAN.md gotchas).
6. Data commit: the routed curve CSV, updated
   `subarrays_revf_mfs_band4_snapshot.csv` caps, the per-combo report, and
   the rebuilt combined report -- only once bmason has reviewed.  (8 Sep
   2026: routed CSV `sa_select/data/revf_snapshot_band4_curves.csv` and docs
   committed; report review is A3.)

## 4 Sep MFS snapshot simulation pilot — optional (superseded by production above)

The Band-4 snapshot simulator path is ready for the safe first half of the
nchan/RSS pilot. It creates **only** core and main measurement sets, does not
run tclean or mutate production result tables, and consumes one Slurm queue
slot. Each nchan has an isolated manifest and scratch MS directory.

```bash
# 27 channels = 0.5 GHz/channel across the 13.5-GHz Band-4 window;
# 54 is one deliberately limited convergence check at 0.25 GHz/channel.
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_mfs_snapshot_sim_pilot.sh

# Monitor the umbrella job and inspect the per-run resource logs.
squeue -u bmason72 -o "%.18i %.22j %.10T %.12M %.6D %R"
grep -E "created |reusing existing|Maximum resident set size|Elapsed \(wall clock\)" \
  /work2/10240/bmason72/stampede3/mfs_snapshot_sim_<JOBID>_*.log

```

Success means every per-run log reports `created` or validated `reusing
existing`, the umbrella job exits 0, snapshot validation finds exactly one
integration, and MaxRSS leaves comfortable node headroom. Re-running either
command is safe and revalidates/reuses its own MS.

The two nchan values test whether the derived beam/skirt/eta quantities have
already converged at the proposed 0.5-GHz spacing while also measuring memory;
there is no plan to continue to 128--512 unless 27 versus 54 fails that test.

This is **not** the production MFS snapshot campaign; it is a lighter-weight
confirmation of the 0.5-GHz channel spacing, not a gate on it (see the
"MFS snapshot production run" section at the top of this file, which IS
ready to launch via `submit_campaign.sh --mode mfs`). As of 6 Sep 2026 the
adaptive MFS contract stays parked (D3/D4); production uses the full-grid
`submit_campaign.sh` chain on a denser 21-value robust grid (step 0.2), not
the adaptive sampler or the MFS-4 wave runner.

## MFS imaging pilot (nchan convergence + timing) — optional (not a gate)

The imaging half of the same Band-4 pilot: seeds -> pilot points (10
non-seed lattice points, shared verbatim across nchan variants) ->
points-file sweep -> nchan-convergence compare (>=2 `--nchan-list` values) or
a timing-only cost benchmark (1 value). It reuses the MSes the simulation
pilot above already created (same `pilot-nchan0NN-equal` variant naming), and
also works standalone for `--sim-mode track` (simulates the missing MS
itself). One Slurm queue slot; never runs `submit_campaign.sh`'s
full-grid/fill path.

```bash
# nchan 32 is pinned (bmason, 6 Sep 2026); bmason decided 7 Sep 2026 this
# confirmation is not needed; the launcher stays for reference
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_mfs_imaging_pilot.sh

# track 27 cost/timing benchmark only (no convergence criteria evaluated)
# [Dropped 6 Sep 2026 (D4): no MFS track campaign is planned; not needed. Command left in place for reference.]
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_mfs_imaging_pilot.sh \
  --sim-mode track --nchan-list 27

# dry-run either command first to see the exact sbatch line without submitting
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_mfs_imaging_pilot.sh --dry-run

# Monitor and inspect per-phase logs (seeds / points / sweep per variant+subarray).
squeue -u bmason72 -o "%.18i %.22j %.10T %.12M %.6D %R"
grep -E "launching |FAILED|beam .*eta|Result: |Maximum resident set size" \
  /work2/10240/bmason72/stampede3/mfs_imaging_pilot_<JOBID>_*.log
```

Success: every phase-1/phase-3 per-run log shows the point measured (no
`FAILED` lines), and the job log's embedded `nchan_convergence_vs_*.md` (or
`timing_*.md` in single-variant mode) ends `## Result: PASS`. Exit codes:
0 = pass/timing-only, 3 = sweeps clean but nchan-convergence criteria failed,
non-zero (1) = a sweep itself failed (compare still runs and reports both).

## PSF backfill (cut-bearing anchors)

See `docs/architecture/PSF_DIAGNOSTICS.md` for what the PSF metrics (half-power width,
restoring beam, confusion, nearest-PSF lookup) mean; this section is the
commands only.

`curvegen/backfill_psf.sbatch` is a Slurm job array, one task per
`(rev, sim_mode)` combo (this table predates the `band` axis; `band4` has
no PSF-backfill array slot yet):

| array index | combo |
|---|---|
| 0 | revF track |
| 1 | revF snapshot |
| 2 | revD track |
| 3 | revD snapshot |
| 4 | revC track |

```bash
# dry-run first (counts anchors, images nothing); 4 Sep: revF track 3, revD track 10, revD snapshot 524
cd /home1/10240/bmason72/Code/ngvla_subarrays/curvegen
NGVLA_REV=revD NGVLA_SIM_MODE=track /work2/10240/bmason72/stampede3/casaenv/bin/casapy backfill_psf.py --dry-run
sbatch --array=0 /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/backfill_psf.sbatch   # revF track
sbatch --array=2 /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/backfill_psf.sbatch   # revD track
sbatch --array=3 /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/backfill_psf.sbatch   # revD snapshot (524 anchors; long)
```

Backfill is resumable (cut-bearing anchors are skipped on the next run), so a
task that hits the 47-hour walltime ceiling continues on resubmit rather than
losing progress.

After a backfill run, regenerate the reports (see "Reports" below for the
full commands): `export_psf_data.py --all`, then
`make_report.py --combined reports/ngvla-curves.html` and
`make_report.py --combined --release`.

## 17 Aug release wave — COMPLETE (harvested 18 Aug; see docs/plans/PLAN.md 18-Aug delta)

Outcome (all 11 jobs exit 0): retrofit wave 2 tracks (3415615_{0,2}) +
backfills (3415617_0, 3415618_2); revC/track campaign end-to-end (prep
3415634 → sweep 3415635_0-3 → collect 3415636).  The revC `--array=4`
PSF backfill from the original sheet was NEVER NEEDED — `backfill_psf.py
--dry-run` shows every revC anchor already cut-bearing (fresh campaigns
capture axis cuts natively).  Combined + release reports rebuilt 18 Aug;
data committed.

Wave-2 convergence: revF/track 6/14 maps "no proposals", revD/track 2/9;
the rest stopped at the 80-eval audit cap.  All step features again
classified genuine.  revC residual budget-limited steps: long 0.74 (both
curves), main+long imaging 0.78 / ptsrc 0.30; all else ≤ 0.22.

## Retrofit wave 3 — LAUNCHED 18 Aug (retrofit 3418621_{0,2}; backfills 3418623_0, 3418624_2)

bmason launched the tracks-only variant (combos 0 and 2; no revC retrofit).

**Status 19 Aug pm:** retrofits 3418621_0/2 COMPLETED exit 0 (their collects
rebuilt per-combo + combined reports and PSF exports 09:44 / 16:01); all
three range-refresh backfills are now launched and RUNNING: 3418623_0 revF,
3418624_2 revD, and 3421939_4 revC.  **The 19 Aug 11:32 release-page rebuild
was PREMATURE** — it embeds mostly 3-FWHM cuts (revF 0/2839 at 10 FWHM,
revD 451/2852, revC 0/1935; verified by decoding its payloads) because the
backfills carry the anchor refresh.  Rebuild both reports again AFTER the
three backfills drain; harvest checklist in the docs/plans/PLAN.md 19-Aug delta.

**PSF range upgrade rides along (18 Aug pm):** capture now goes to 10 FWHM
(was 3; `measure.CAPTURE_RMAX_FWHM`) and backfill treats shorter-range cuts
as stale.  So the two QUEUED backfills refresh EVERY displayed-curve anchor
for combos 0 and 2 — the scale of the original full backfill, well inside
the 47 h walltime, resumable as always.  revC (combo 4) was launched later
as 3421939_4 because its anchors are stale too.  The launch command was:

```
sbatch --array=4 /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/backfill_psf.sbatch
```

Snapshots (combos 1, 3) stay at 3 FWHM — not in the release; the report
renders each point at its own captured range.  If the retrofit started
before the range change was committed, its early captures are 3-FWHM;
the dependent backfill then refreshes them (self-healing, no action).

```
# After it drains: rebuild the internal + release reports
cd /home1/10240/bmason72/Code/ngvla_subarrays/curvegen && \
/work2/10240/bmason72/stampede3/casaenv/bin/casapy make_report.py --combined reports/ngvla-curves.html && \
/work2/10240/bmason72/stampede3/casaenv/bin/casapy make_report.py --combined --release
```

QA: retrofit logs per "Adaptive retrofit wave" below.  Job logs land in
/work2/10240/bmason72/stampede3/ (the July wave's were archived to
oldNgvlaLogs/).  Combo indices: 0=revF/track, 1=revF/snapshot, 2=revD/track,
3=revD/snapshot, 4=revC/track (the sbatch COMBOS arrays; appended, never
reordered).

Run everything below **from a login node** (compute nodes cannot `sbatch`).
All commands use absolute paths, so your current directory does not matter.
`$USER` = bmason72; job logs land in `/work2/10240/bmason72/stampede3/`
(prep_<id>.log, sweep_<id>_<task>.log, collect_<id>.log, regen_ms_<id>_<task>.log).

The campaign pipeline is 3 chained stages: **prep** (cfgs + seeds + beam caps —
the QA gate) → **sweep** (job array; sweep_parallel → fill_grid → refine) →
**collect** (curves CSV + per-combo report + the combined all-campaigns
report).  Each stage waits for the previous via `afterok`.  Everything is
resumable: re-running a campaign continues where it left off.

## State (15 Jul 2026)

- **All four base campaigns are DONE** (13–14 Jul): revF/track (mature),
  revF/snapshot, revD/track, revD/snapshot.  Curves + reports exist for all.
- **Curve-defect diagnosis complete** (docs/plans/PLAN.md, 15 Jul): the visible
  jumps/staircases are refinement-budget starvation (worse: the old refine
  chased invisible eta>5 fringe jumps and never chased point-source-curve
  jumps — both fixed in `refine.py`); one corrupt snapshot LONG row was
  stripped; snapshot curves *legitimately* start at ≈ the natural beam for
  sparse single-component subarrays (single-integration uv occupancy —
  physics, not missing data; see the snapshot note in the report).
- **MS stores moved to $WORK** (`$WORK/ngvla_curvegen/ms*`): `$SCRATCH` is
  purged periodically; only the disposable tclean work dirs stay on scratch.
  `curvegen/ms` symlink + `NGVLA_MS_BASE` route everything automatically.

## State after the 15 Jul evening polish attempt (diagnosed + fixed 16 Jul)

The four polish campaigns were submitted 15 Jul ~18:20.  Outcome:

- **Every refine stage that had real work CORE-DUMPED** with
  `casacore FiledesIO ... Disk quota exceeded`: Slurm jobs inherit the cwd of
  the SUBMISSION directory (the repo, on $HOME, 14 GB quota), and plain
  `refine.py` — unlike sweep_parallel/fill_grid — has no scratch-cwd
  management, so its big tcleans dumped multi-GB TempLattice images into the
  repo until home filled.  The earlier campaigns dodged this only by
  submission-directory luck.  **FIXED**: all three campaign sbatches now pin
  their cwd to `$NGVLA_SCRATCH/run_<jobid>[_<task>]`.  The ~9 GB of
  TempLattice/casa-log debris in the repo has been deleted.
- **revF/track prep FAILED instantly** (job 3314391): `fill_beam_caps.py`
  hard-exited on the default combo instead of no-op'ing (first time
  revF/track ever went through submit_campaign.sh).  **FIXED** (successful
  no-op, like `--verify`).  Its dependent sweep/collect jobs can never run.
- **revD/track's collect job was never created** (prep 3314261 + sweep
  3314262 exist; no collect) — most likely the third sbatch submission
  failed silently; its curves CSV is stale.  A clean resubmit supersedes it.
- **Partial gains landed anyway** (refine points measured before the crash
  are recorded; everything is resumable): both snapshot campaigns collected
  and refreshed their CSVs + reports (e.g. revD/snapshot `long` +54 points,
  worst step 1.02 → 0.72).

### 16 Jul relaunch — OUTCOME (three campaigns DONE)

bmason relaunched revF/snapshot, revD/snapshot, revD/track the morning of
16 Jul; all sweeps COMPLETED cleanly with the cwd fix (no crashes, no
budget exhaustion except revD/track `long`).  revD/track's collect job was
again lost to the queue limit (see "If a submit fails") — its collect +
report + PSF export were run locally the same day, so **all three
campaigns' curve CSVs, reports, and PSF payloads are current.**

Post-polish residual steps (from the refine logs; everything else ≤ 0.25
on BOTH curves — e.g. revF/snapshot main+long imaging 1.42 → 0.24,
revD/track mid+long spike and main ptsrc: FIXED):

| campaign | survivors (worst in-band Δη) | why it survived |
|---|---|---|
| revF snapshot | main+long ptsrc 0.48, l+m+s+c-o ptsrc 0.50, main ptsrc 0.45 | candidates exhausted (not budget) |
| revD snapshot | main+long ptsrc 1.58, long 0.72 both curves, main ptsrc 0.41 | candidates exhausted; long +0 points |
| revD track | long imaging 1.21 (**budget hit** — a resubmit continues), main+long imaging 1.09, spiral+mid imaging 0.36, main+long ptsrc 0.33 | long: budget; others: candidates exhausted |
| revF track (16 Jul pm) | main+long ptsrc 0.38 (+0 pts), l+m+s+c-o ptsrc 0.49→0.42 (+5 pts) | candidates exhausted; ALL imaging ≤0.19 |

"Candidates exhausted" = refine measured every bracketing probe its
generator can propose and the jump stayed — per the polish assumption
(docs/architecture/ETA_JUMPS.md), that is now real evidence of physics/branch transitions
(the snapshot natural-end eta cliffs especially), not under-sampling.
Next levers, bmason's call: (a) resubmit revD/track polish (helps `long`
only), (b) the logged codex advisories — dense 1-D taper scans through the
surviving intervals and/or bisection-style direct resolution targeting in
refine, (c) accept + document.

### 16 Jul evening: revF/track polish — DONE (POLISH complete, 4 of 4)

bmason launched it 16 Jul 16:19 (right after commit c643dca, so the
committed docs briefly said "still to launch").  Full chain completed
16:39 — prep 3318072 → sweep 3318073_0–5 → collect 3318074 — the first
revF/track chain to run end-to-end through `submit_campaign.sh`.  Collect
rebuilt the per-combo + combined reports and PSF payloads the same minute,
so reports are CURRENT; survivors added to the table above.  The only
follow-up launch on offer is the optional revD/track resubmit (§1 below,
continues its budget-limited `long` imaging refine; all else no-ops) —
part of bmason's survivors decision.

## 21 Jul wave — escalated refine + PSF anchor backfill (launch sheet)

The 21 Jul code upgrade (docs/plans/PLAN.md 21-Jul part-2 delta) gives refine.py an
escalation ladder (E1 secant / E2 staged taper scans / E3 homogeneous gaps /
E4 bumps) that targets every defect bmason flagged on 21 Jul, plus P1 axis-cut
capture (new refine points carry PSF cuts natively) and the P2 anchor-backfill
job.  Wave order (queue limit: verify all three ids per campaign):

```
# 1. CANARY first, alone (most defects; biggest budget):
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_campaign.sh revD track --time 47:00:00 --refine-budget 240 --refine-rounds 12
#    ... then chain its backfill (combo index 2) on the collect job id:
sbatch --array=2 --dependency=afterok:<revD_track_COLLECT_id> /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/backfill_psf.sbatch

# 2. INSPECT the canary sweep logs before the rest:
grep -E "refined|budget|worst|escalation|E2 " /work2/10240/bmason72/stampede3/sweep_<ID>_*.log
#    sane = E2 plans with small-taper scans at both bracket robusts, terminal
#    "sampled resolution discontinuity"/"high-penalty" classifications, no
#    runaway budget.
# 2'. SUPERSEDED (21 Jul evening, bmason): the remaining three escalation
#     campaigns are replaced by the ADAPTIVE RETROFIT below.
```

### Adaptive retrofit wave (REPLACES escalation campaigns 2-4; 21 Jul pm)

The adaptive sampler (curvegen/adaptive.py, spec docs/features/MFS2_ADAPTIVE_SAMPLER_SPEC.md)
runs certification-first on every existing map and measures only what your
tolerances still need.  Certification pass (21 Jul): first wave = 1508 evals
across all 46 maps (revF/track 537, revF/snapshot 391, revD/track 342-stale,
revD/snapshot 238); full retrofit ~2-3 shrinking waves, audit-capped at
80 new evals/map.  After the CANARY COLLECT (3333954) completes:

```
scancel 3333958        # requeue revD/track PSF backfill BEHIND the retrofit
RID=$(sbatch --parsable --array=0-3 /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/adaptive_retrofit.sbatch | tail -1)
# PSF backfills per combo, each after ITS retrofit task (retrofit moves anchors):
for K in 0 1 2 3; do sbatch --array=$K --dependency=afterok:${RID}_$K /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/backfill_psf.sbatch; done
```

Each retrofit task ends with its own collect + per-combo report + combined
report + PSF export (non-blocking), so reports refresh automatically; the
backfills then add anchor cuts.  QA per task:
`grep -E "wave |adaptive:|step|ridge" /work2/10240/bmason72/stampede3/retrofit_*.log`
(healthy = shrinking waves, "stopped: no proposals (converged/classified)").
Known limitation: the per-map budget window resets across a kill+resubmit
(measurements stay perfectly resumable; worst case a resumed task re-spends
up to one audit cap).  NB a NEW candidate defect to watch: revD/snapshot
`long` shows an undocumented second step at ~2.6 mas (certification pass) —
the retrofit will probe it; check its classification in the logs.

```
# after ALL backfills: rebuild the combined report once more
cd /home1/10240/bmason72/Code/ngvla_subarrays/curvegen && \
/work2/10240/bmason72/stampede3/casaenv/bin/casapy make_report.py --combined reports/ngvla-curves.html
```

Notes: backfill combo indices follow config_registry order (0=revF/track,
1=revF/snapshot, 2=revD/track, 3=revD/snapshot); each backfill task re-images
the curve ANCHORS lacking cut-bearing profiles (revF/track: ~949, node-days —
resumable, resubmit if the 47 h ceiling hits) and then re-exports that combo's
PSF payloads.  Campaign collects rebuild per-combo + combined reports as
always — the new display-smoothing (bounded, display-only) rides along
automatically.  Expected outcomes: fillable defects (sawtooth, coarse
columns, most gaps) get filled; genuine snapshot taper-onset cliffs get
CLASSIFIED ("sampled resolution discontinuity" in the logs) — those are
physics, and the honest rendering (a sharp step, never splined over) stays.

## 1. POLISH campaigns — the follow-up refine passes (SUPERSEDED by the 21 Jul wave above)

Base grids are complete, so prep + sweep_parallel + fill_grid are fast no-ops;
each array task effectively runs only the upgraded `refine.py` (both curves,
display-trimmed samples, res-gap chasing) with a bigger budget.  Order is
arbitrary; they can run concurrently (each has its own results dirs).

```
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_campaign.sh revF snapshot --time 24:00:00 --refine-budget 200 --refine-rounds 8
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_campaign.sh revD snapshot --time 24:00:00 --refine-budget 200 --refine-rounds 8
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_campaign.sh revD track     --time 47:00:00 --refine-budget 200 --refine-rounds 8
bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_campaign.sh revF track     --time 47:00:00 --refine-budget 200 --refine-rounds 8
```

The revF/track pass is last/optional but recommended: its two known
point-source steps (main+long Δη 0.38 @ 0.52 mas,
long+mid+spiral+core-outer Δη 0.49 @ 0.51 mas) were never refine targets
before the point-source-chasing fix.

Defect targets these passes should fix (from the 15 Jul census — worst
in-band adjacent Δη on the *rendered* curves):

| campaign | worst offenders (curve, Δη @ res) |
|---|---|
| revD track | main+long (imaging 1.16 @ 0.92 mas, double jump), spiral+mid (imaging 2×0.36 staircase), mid+long (imaging 0.27 spike @ 1.1 mas), main (ptsrc 0.40), long (ptsrc 0.41) |
| revF snapshot | main+long (ptsrc 1.42 @ 3.5 mas), main (ptsrc 0.45 @ 21.7 mas), long+mid+spiral+core-outer (0.65–0.71) |
| revD snapshot | main+long (1.53 @ 3.3 mas), long (0.80 + three ×1.4–2.0 res gaps), main (ptsrc 0.41) |
| revF track | main+long ptsrc 0.38, long+mid+spiral+core-outer ptsrc 0.49 |

Residual fragmentation on snapshot LONG curves after the pass is expected
(honest sparse instantaneous uv coverage) — the report now says so.

### Watch / QA-gate (same as ever)
```
squeue -u bmason72 -o "%.10i %.14j %.8T %.10M %.6D %R"
grep -E "refined|budget|worst" /work2/10240/bmason72/stampede3/sweep_<SWEEP_ID>_<task>.log
```
Success criterion per subarray: `worst in-band step` ≤ ~0.25 for BOTH
`(imaging)` and `(ptsrc)` lines, or a budget-reached line worth reading.

After the polish campaigns land, the next campaign to stage is the **PSF
anchor backfill** (docs/plans/PLAN.md "PSF inspector plan", task P2) — it must wait for
polish because refinement moves the envelope anchors it targets.

## 2. MS regeneration (insurance — run after any scratch purge, or never)

One array task per combo; re-simulates only MISSING MSes into
`$WORK/ngvla_curvegen` (idempotent, safe any time):

```
sbatch --array=0-3 /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/regen_ms.sbatch
```

Nothing else needs regenerating: sweep results (the expensive part) are CSVs
in the git repo; tclean work dirs are recreated per run.

## 3. Reports

- Flagship (internal): `curvegen/reports/ngvla-curves.html` — ALL campaigns
  with a campaign dropdown (top right).  PSF data lazy-loads from the
  sibling `reports/psf/` directory, which must travel with the HTML.
  Rebuild locally any time:
  ```
  cd /home1/10240/bmason72/Code/ngvla_subarrays/curvegen && \
  /work2/10240/bmason72/stampede3/casaenv/bin/casapy make_report.py --combined reports/ngvla-curves.html
  ```
- Release (public): `curvegen/reports/ngvla-curves-release.html` — the three
  track campaigns, **fully standalone** (~17 MB: all PSF payloads embedded
  gzip+base64, inflated in-browser on first use).  scp/distribute the ONE
  file; no psf/ directory needed.  Rebuild:
  ```
  /work2/10240/bmason72/stampede3/casaenv/bin/casapy make_report.py --combined --release
  ```
- Per-combo reports still build as before (`--rev/--sim-mode`); the campaign
  collect stage refreshes the internal reports automatically.  NB the
  release page is NOT rebuilt by collect — rebuild it by hand after new
  data lands.

## Handy monitoring

```
squeue -u bmason72 -o "%.10i %.14j %.8T %.10M %.6D %R"          # my queue
sacct -X -S today --format=JobID,JobName,State,Elapsed,End      # today's jobs
```

Cancel an entire campaign (all its jobs):
```
scancel -u bmason72 --name=ngvla_prep
scancel -u bmason72 --name=ngvla_sweep
scancel -u bmason72 --name=ngvla_collect
```

## Where the results land

- Sweep CSVs + PSF profiles: `curvegen/results-<rev>_<mode>/` (repo)
- Curves table (registry-routed): `sa_select/data/<rev>_<mode>_curves.csv`
- MS stores (persistent): `$WORK/ngvla_curvegen/ms*`
- tclean scratch (disposable): `$SCRATCH/ngvla_curvegen/work*`
- HTML reports: `curvegen/reports/` (per-combo + `ngvla-curves.html` combined)

## If a submit fails

- **A campaign chain missing its later stage(s)** (a prep with no sweep, or a
  sweep with no collect — seen 15 Jul revD/track and 16 Jul revF/track) →
  almost certainly the per-user queued-job limit: array elements count
  individually, so 3-4 concurrent campaigns (~20+ queued jobs) make later
  `sbatch` calls fail and `submit_campaign.sh` exits mid-chain.  Wait for the
  queue to drain and resubmit that campaign (resumable, harmless); an
  orphaned prep with no dependents just runs its cheap idempotent prep.
- "Job dependency problem" → the captured job id was malformed — run the
  failing `sbatch` alone and read what it printed (see `submit_campaign.sh`).
- Instant task deaths with a bare "SWEEP: ... FAILED" and no Python traceback →
  suspect the shell, not CASA: a bash special variable (`GROUPS`, `UID`,
  `EUID`, `BASH*`, `SHELLOPTS`) being assigned, or `set -u` hitting an unset
  var.  Reproduce the failing snippet interactively on a login node.
- A stage failed midway → just re-run the same `submit_campaign.sh` line; prep
  seeds and measured sweep points are skipped, only the missing work runs.
- History: the 12 Jul across-the-board sweep failure was the `GROUPS` bash
  special variable (fixed 13 Jul; gotcha logged in docs/plans/PLAN.md §13).
