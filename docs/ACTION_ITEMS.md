# Items that need bmason's attention

The one place agents put anything that needs a decision, a review, a launch,
or a manual step from bmason.  Convention: an agent that hits such an item
adds a row here (date raised, what is needed, where the context is) and points
at it from the relevant worklog; when bmason acts, the row moves to "Resolved"
with the decision id used in the worklogs.  Keep rows to two lines.  Newest
open items at the top of each table.

## Open

| # | Raised | Needs from bmason | Context |
| --- | --- | --- | --- |
| A22 | 18 Dec 2026 | Web-calculator "Download subarrays JSON" button: wanted in principle; settle first: which skirt setpoints to export (page offers 0.05-0.20, JSON has 0.10), relaxed imaging points shown on page but dropped from the spline, campaign list (track only). | `docs/architecture/ngect-json-schema.md` "Proposed: download button" |
| A21 | 18 Dec 2026 | Ask Michael Stroh how ngECT loads `subarray_data.json`: does it iterate top-level keys (would list `_meta`)? which beam convention does its resolution input use (ours geometric mean, his quadrature sum, about sqrt 2)? which subarray names does it look up? Also: the Rev C `long` point-source spline excludes the natural beam (dropped span 0.26-1.45 mas), so a reader that ignores the domain fields extrapolates there; look at that curve. | `docs/architecture/ngect-json-schema.md` "Open questions" |
| A20 | 18 Dec 2026 | Supply the official Rev F configuration description (Carilli et al.).  Decision (bmason 18 Dec): b_min/b_max follow its convention.  Memo 121 "physical (unprojected)" values match 3-D \|B\| (what we use), not the 2-D tangent-plane distance; the two differ by <0.01% except on Long.  Related, not decided: memo 67's LAS coefficients were calibrated against the *projected* b_min in the simulated uv data, but we apply 0.80 to geometric b_min (core: 37.3 m projected vs 42.15 m geometric at dec +24, ±2 h). | `docs/architecture/mstroh_comparison.md` "Baseline-length conventions" |
| A17 | 24 Sep 2026 | **Polish refine of the four new subarrays** (bmason: imaging-curve bump). **LAUNCHED 18 Dec 2026 — freeze active.** After collect: pull on TACC, then regenerate the Rev F ngECT JSON (`python3 -m sa_select.export_ngect`). Workers are done editing `curvegen/` (24 Sep evening); S7 data committed 1 Oct, so ready to launch. Command: `bash /home1/10240/bmason72/Code/ngvla_subarrays/curvegen/submit_campaign.sh revF track --subarrays "spiral+5 spiral+10 mid+spiral+5 mid+spiral+10" --refine-budget 200 --refine-rounds 8 --time 24:00:00`. Freeze applies while it runs. | `docs/worklog/spiral-plus.md` 24 Sep |
| A14 | 8 Sep 2026 | Possible later (not prioritised, bmason 8 Sep): more simulations to separate snapshot sparsity from bandwidth filling — the registered `revF/track/band4` MFS track run and/or a small mono-snapshot pilot at smaller imsize. | `docs/worklog/mfs-campaigns.md` 8 Sep; `docs/worklog/mfs-leverage-consult-2026-09-08.md` |
| A12 | 7 Sep 2026 | Read the open questions in the curve-product design note and answer them before any refactor work is scheduled. | `docs/architecture/curve-product-design.md` "Open questions for bmason" |
| A11 | 7 Sep 2026 | Decide whether to pursue more sweep parallelism (pylauncher) once this run's timing is known. Optional. | wishlist item 3; `docs/worklog/wishlist-consult-2026-09-07.md` |
| A10 | 7 Sep 2026 | Delete (or explain) the stray empty directory `~/Code/skills/mkdir`. | `docs/worklog/mfs-campaigns.md` 7 Sep |
| A9 | 7 Sep 2026 | Two optional pilots proposed by the tclean consult: paired Briggs+taper points at fixed vs grown FOV; a small MT-MFS nterms=2 tt0 subset. Say yes, no, or later. | `docs/worklog/mfs-tclean-consult-2026-09-07.md`; D9 in `docs/worklog/mfs-campaigns.md` |
| A8 | 7 Sep 2026 | Define the LONG combos rule (which short baselines involving LONG are filtered; the old utilities cut at ~150 m). Needed before any LONG subarray is added. | wishlist item 4; `artifacts/saUtil.py` `filter_spurious_shorts` |
| A7 | 7 Sep 2026 | Decide which further campaigns to run: remaining Rev F MFS subarrays. (The spiral+5/+10 half is answered — D12, 21 Sep 2026: revF/track only for now.) | wishlist item 5; `docs/worklog/spiral-plus.md` |
| A6 | 7 Sep 2026 | Review the ngVLA imaging skill draft: `skills/ngvla-imaging/SKILL.md` + `references/` (5 files); install per `docs/ops/SKILLS_INSTALL.md` once approved. | wishlist item 7 |
| A5 | 7 Sep 2026 | Choose install scope for the ALMA and radio-analyst skills (Claude Code personal vs project; Codex) and run the install commands agents may not run. Instructions: `docs/ops/SKILLS_INSTALL.md` (ready; commit 81dedb5). | wishlist item 8; `~/Code/skills/` |
| A4 | 7 Sep 2026 | Approve merging `feature/curve-limits` into main. (`feature/spiral-plus` merged 21 Sep 2026, D13; no longer part of this item.) | `docs/plans/NEXT_AGENT.md` "Pending merges" |
| A3 | 7 Sep 2026 | Review the Rev F MFS snapshot report view (PSF panels present since 8 Sep) and the robust-axis behaviour; confirm the committed band4 curves are acceptable for production use. | `docs/ops/RUN_CAMPAIGNS.md` top section; `docs/worklog/mfs-campaigns.md` |
| A2 | 18 Aug 2026 | Memo T6: review comments beyond the section 4 paragraph 1 stop marker in `memo/myComments.tex`; then the final editorial pass and release tag. | `docs/plans/RELEASE_PLAN.md` T6 |
| A1 | 7 Sep 2026 | Add rows to `sa_select/data/curve_limits.csv` only when a curve needs a manual valid range (none yet). | `docs/worklog/curve-limits.md` (branch `feature/curve-limits`) |

## Resolved

| # | Raised | Resolved | Decision |
| --- | --- | --- | --- |
| R15 | 1 Oct 2026 | 14 Oct 2026 | A18 done: `test_export_ngect` dataless-offered test now uses its own fixture; `test_baseline_ranking` accepts spiral+5/+10 ranking above spiral (D17). Suite 521 OK (1 skip). |
| R14 | 24 Sep 2026 | 1 Oct 2026 | Report-chart fix, colour reassignment and add-a-subarray checklist committed (was A16); the two data-driven test failures moved to A18. |
| R13 | 21 Sep 2026 | 1 Oct 2026 | S7 done (was A15): CSV diff insertions-only, report reviewed by bmason; no beam cap for spiral+10 (D16); spiral+5 outranking spiral under efficient accepted as valid (D17). Data committed, freeze lifted. |
| R12 | 8 Sep 2026 | 8 Sep 2026 | merged 8 Sep, PSF export band-qualified, reports rebuilt. |
| R11 | 7 Sep 2026 | 7 Sep 2026 | spiral+5/+10 antenna selection confirmed as built (D11): nearest core antenna in the tangent plane to each arm's tip, iterated inward. `docs/worklog/spiral-plus.md` |
| R10 | 7 Sep 2026 | 7 Sep 2026 | 27-vs-54 channel confirmation pilot not needed (D10). |
| R9 | 7 Sep 2026 | 7 Sep 2026 | Keep the fixed-imsize image-geometry convention; document it precisely (D9). |
| R8 | 6 Sep 2026 | 7 Sep 2026 | Launcher interface `--mode mfs|1chan`; band key internal. |
| R7 | 6 Sep 2026 | 6 Sep 2026 | Both curves, 7 subarrays, "MFS snapshot" report view, chain with refine, robust step 0.2 (D5 to D8). |
| R6 | 5 Sep 2026 | 6 Sep 2026 | Adaptive sampler parked; Band 4 snapshot only on the full grid; no track run or timing benchmark (D3, D4). |
| R5 | 5 Sep 2026 | 6 Sep 2026 | nchan 32; Band 4 only, other bands scaled (D1, D2). |
