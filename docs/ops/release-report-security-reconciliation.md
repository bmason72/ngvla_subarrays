# Release report security: reconciliation of two reviews

Date: 1 Oct 2026. Status: **reconciled with bmason.**

Two agents, Codex and Claude, independently reviewed the public release HTML
(`curvegen/reports/ngvla-curves-release.html`, 24 Sep build), its generator, and
the repo. This document is the authoritative outcome.

**Outcome:**
- No finding is ranked Medium or higher for the posted artifact, and nothing
  blocks publication.
- The only work done now is documentation: the not-for-network warnings in
  `README.md`, the `sa_select` docstring, and comments at the pipeline's `exec`
  and `os.system` sites. The vendored calculator file is left unedited, because
  `tests/test_sensitivity_data` pins its checksum; README covers its pickle use.
- All code hardening is deferred to the backlog in
  [the plan](../plans/release-report-security-plan.md), in the revised order
  given below.

bmason decided (1 Oct 2026) that these are **not** concerns:
- the git SHA, dirty flag and timestamp in the footer;
- the `uvrange_cut_note` text;
- which campaigns are released and which are internal.

The only criterion is whether an outsider can exploit what is posted.

Inputs: the independent Claude review in Appendix A, and
[the Codex review](release-report-security-review.md) and
[the Codex plan](../plans/release-report-security-plan.md).

## Checks against the posted artifact (24 Sep build, checked 1 Oct)
- The main `INJECTED` payload parses as **strict JSON**: 16.6 MB, no NaN or Infinity
  (the NaN tokens in the file are all in template JS code). `allow_nan=False` is
  therefore safe on current data.
- Weighting values in the release data: only `briggs` and `natural`.
- All 36 PSF blocks are present, so the sibling-script fallback never fires.
- Neither review found a `</script>` breakout.
- **Conclusion: nothing blocks publishing the current artifact.**

## Codex findings
| ID | Codex | Verdict | Reasoning |
|----|-------|---------|-----------|
| V1 JSON breaks out of `<script>` | Medium (conditional) | **Confirmed; severity → Low (hardening)** | Exploiting it needs write access to build inputs (profile JSONL, CSVs), and anyone with that can edit the template directly. A visitor cannot reach it, and the posted artifact is clean. The fix is cheap (one helper), so do it anyway. Codex's concrete path (profile key at export_psf_data.py:224 → make_report:630) is valid and more specific than mine. |
| V2 `p.weighting` into innerHTML | Medium (conditional) | **Confirmed; severity → Low** | Same prerequisite as V1. The current data holds only the briggs/natural enum. |
| PSF sibling-script fallback | Hardening | **Confirmed, Info/Low** | Dormant: all blocks are present. It matters only on a host where others can write `psf/` next to the page. |
| No CSP | Hardening | **Confirmed, Info** | Defence in depth only. |
| Resource limits / bounded inflation | Low | **Agree it is low; recommend dropping it** | The payloads are our own data and the page is already 57 MB. Bounded inflation adds a new way to fail (a legitimately large payload would silently show no panel) and gives no security benefit when the inputs are trusted. |
| PSF ID validation / attribute escaping | Hardening | **Confirmed, Info** | The regex already excludes `"`. A strict ID grammar at build time costs little. |
| Error strings in payload (make_report:756-768) | Hardening | **Confirmed, Info** | No paths are in the current artifact. A short status instead of raw exception text is reasonable but optional. |
| Hosting: dedicated origin, nosniff, upload only the HTML | Ops | **Confirmed, good advice** | Claude did not cover this; adopt it as a checklist. |

## Findings Claude made that Codex missed
- **Other HTML sinks, named specifically.** `h1_html`, `sub_html` and `note_html` take registry
  fields (rev, sim_mode, band, noise_policy) unescaped (make_report.py:1035-1100). The tooltip
  (`ttHtml` template:1667 → `showTT` innerHTML :590) takes `name` and `p.*`. Codex mentions
  "other sinks" only in general terms. Severity: Low.
- The PSF `querySelector` (template:505) runs outside the try. An odd ID throws and leaves
  that panel stuck waiting. This is robustness, not security.
- The title `.replace()` (make_report:1263) runs after the data is injected, so it also
  rewrites matching strings inside the data. A correctness bug.
- No `<!doctype html>`, so the page renders in quirks mode.
- **Repo and history** (Codex did not look at these): no secrets in the full history;
  `AST25010` and home paths in the sbatch files; TACC hostnames and a gmail address in
  commit author emails; pickle, `exec` and `os.system` in the calculator and pipeline; no
  NOTICE file for the vendored tools. These matter only if the repo goes public. Per
  bmason, add a documented **"do not expose sa_select or the sensitivity calculator as a
  network service"** warning.

## Critique of the Codex plan
**Ordering**
- Split phase 1. **1a** is the serializer helper plus the textContent table and tooltip:
  mechanical, low-risk, test first. **1b** is ingestion validation: it can reject
  existing campaign data, so validate at report build time against every existing
  campaign (not just release), and make it a build error, never a silent drop.
- Phase 2 (release inline-only) is cheap and should come before phase 4: the CSP depends
  on it, because `script-src` without `'self'` requires that no sibling script is loaded.
- Drop phase 3, or keep only the manifest (expected IDs plus digests), which doubles as a
  regression check.
- Phase 4 (CSP) is optional. Compute the hash as the very last step, after the title
  `.replace()` and the PSF embedding, and add a test that recomputes it from the output.
- Add a new item: docstring and README/docs warnings on sa_select and the calculator
  (pickle, `exec`, `os.system`).
- Freeze: no stage is running, but the S7 check and data commit (A15/A16) are pending.
  Do this in a worktree regardless.

**Missing tests**
- **Payload-equivalence regression.** Decode `INJECTED` and all 36 PSF blocks from the
  old and new release builds and assert they are deep-equal. This is the main protection
  against fixes that silently change science output. Not in the plan.
- **JS parses the escaped serialization.** Use quickjs (already in casaenv and used by
  tests/test_report_*) to evaluate `const X = <serialized>` and compare it with the input.
  The plan says "browser tests", but TACC has no browser harness; specify quickjs plus
  one manual browser smoke test by bmason.
- A test that `</script` (any case) and `<!--` are absent from the serialized data.
- Release-mode test: with one block removed, no `script.src` is created (quickjs DOM
  stub), and the panel shows the unavailable message.
- A CSP test that recomputes the hash from the final file bytes.

**Fixes that could introduce new problems**
- textContent rewrite: the data table is safe (fmtRes and validationLabel return plain
  text). The tooltip and `h1_html`/`note_html` deliberately carry markup (`&eta;`,
  `<sub>`, `<strong>`). Switching those to textContent would show the markup as literal
  text. Escape only the variable fields and keep the constant markup.
- `allow_nan=False`: safe now (verified strict). In future, a NaN in data becomes a hard
  build failure where today it is valid JS `NaN`. That is intended, but say so in the
  error message.
- U+2028/2029 escaping is redundant while `ensure_ascii=True` (the default). This is
  harmless, but don't let the helper switch to `ensure_ascii=False`.
- Bounded inflation and size budgets: a false failure on legitimate growth means missing
  panels in a published page.
- Meta CSP blocks the non-release psf/ fallback; emit it only in release builds.
- Weighting and profile-key enum validation could reject keys from older campaigns
  (revC/revD); test against all of them.

**Should anything block publication?** No, for the current 24 Sep artifact. If the release
is **regenerated** before the fixes land, re-run the artifact checks: strict JSON, no
`</script` in data, weighting enum, 36/36 blocks. Post only the HTML file, not the
`reports/` directory, and do not post a `psf/` directory beside it.

## Appendix A: Claude's independent review (before reading Codex's)

Written without reading `docs/ops/release-report-security-review.md` or
`docs/plans/release-report-security-plan.md`.
Detailed working notes were kept outside the repo, in untracked `tmp/security-review/`.

Threat model: a static, self-contained HTML page on a public web server. It has no
server code, logins or forms, and all of its inputs come from inside the repo.

**No High findings.**

### The release page itself (`curvegen/reports/ngvla-curves-release.html`, 24 Sep build)
Verified clean:
- The page and all 36 decoded PSF payloads contain no paths, usernames, hostnames,
  emails, job IDs, keys, tracebacks or CASA log text.
- It contains only the revF/revD/revC track campaigns.
- It loads nothing from outside: no CDN, fonts, fetch or analytics.
- It reads nothing from the URL, `postMessage` or browser storage, and uses no
  `eval` or inline event handlers.
- Its only link is https://ngect.nrao.edu.

| # | Sev | Finding | Where | Fix |
|---|-----|---------|-------|-----|
| R1 | Low | Footer shows the full git SHA with `-dirty`, plus the build time and timezone | make_report.py:950-989 | Release from a clean, tagged commit; for release builds, refuse a dirty tree or show the tag only |
| R2 | Low | `uvrange_cut_note` "...see curvegen/build_baseline_data.py module docstring (bmason, 11 Sep 2026)", repeated 36 times in the JSON (visible in page source) | build_baseline_data.py:95-104 → make_report.py:749-765 | Shorten to a public-facing note or drop it from the release payload |
| R3 | Med (process) | `ngvla-curves.html` and the snapshot and band-4 campaign reports include unreleased campaigns and a `docs/plans/PLAN.md` reference | reports/ | Publish only the `--release` file; consider writing it to a separate `public/` folder |
| R4 | Info | The `(internal key: band4)` note would appear if band 4 is ever released (not in the current release) | make_report.py:~1072 | Remove it |

### Generator and template hardening (not exploitable today; matters if inputs ever come from outside the repo)
| # | Sev | Finding | Where | Fix |
|---|-----|---------|-------|-----|
| C1 | Low-Med | `json.dumps` output goes into `<script>` without escaping `<`, `>` or `&`; a `</script>` in any CSV or note would break out of the script block | make_report.py:929, 1262 | Add one helper that escapes these as `<` `>` `&`, and check that no `</script` remains |
| C2 | Low | Data strings (`name`, `r.sa`, `p.weighting`, tooltips) go into innerHTML; registry fields go into `h1_html`/`note_html` unescaped | template ~1667-2567; make_report.py:1035-1100 | Add an `esc()` helper or use textContent; `html.escape` the registry fields |
| C3 | Low | PSF id goes into the attribute and `querySelector` unescaped; the lookup is outside the try | make_report.py:1194; template:505 | Check ids against a strict character set at build time |
| C4 | Info | The release page falls back to loading `psf/<key>/*.js` from next to itself (a risk on shared hosting) | template:533-551 | Turn the fallback off in release builds |
| C5 | Info | No CSP and no doctype (renders in quirks mode) | template | Add `<!doctype html>` and a meta CSP with a hash of the main inline script (see `code_review.md`); set `frame-ancestors` on the server if wanted |

### Repo and git history (matters only if the repo is made public)
| # | Sev | Finding | Fix |
|---|-----|---------|-----|
| G1 | Low | No secrets anywhere in the full history (pattern scan; gitleaks is not installed). `.claude/settings.local.json` was committed in 4 early commits: only permission rules and macOS paths | None needed; optionally run gitleaks before going public |
| G2 | Low | Commit author emails contain TACC node hostnames and a personal gmail | History rewrite (`git filter-repo --mailmap`); bmason's call |
| G3 | Low | `#SBATCH -A AST25010` in 11 sbatch files; ~400 hits on `/work2/10240`, `/home1/10240` and `bmason72`, mostly sbatch files and stale `results/attic-uvrange/*.log` | Read these from environment variables; delete the attic logs |
| G4 | Info | `pickle.load` of the calculator's bundled `.pkl` files; `exec()` in the taperability pipeline; `os.system('cp ...')` in create_sim_ms.py:27 | Fine offline; becomes High if sa_select or the calculator is ever run as a web service |
| G5 | Info | pyproject has minimum versions only, no lockfile; no CI; tracked `codex-bridge/` with `._*` junk; vendored NRAO tools have no license or NOTICE | Add a NOTICE crediting the vendored tools; remove the `._*` files |
