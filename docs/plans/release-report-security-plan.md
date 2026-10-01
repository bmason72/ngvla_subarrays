# Release report security remediation plan

Date: 2026-10-01. **Status: reconciled 1 Oct 2026; deferred backlog.** Nothing here
is required for publication.
[The reconciliation](../ops/release-report-security-reconciliation.md) lowered V1 and
V2 from Medium to **Low**, because they need write access to build inputs. bmason
chose to fix only Medium-and-above findings, so no generator changes are scheduled.
The only work done now is the not-for-network warnings (README, `sa_select`
docstring, and comments at the taperability pipeline's `exec` and
`os.system` sites). The vendored calculator
file itself is left unedited: `tests/test_sensitivity_data` pins its checksum.

If this backlog is picked up, use the **revised order and amendments** below. They
take precedence over the original phases, which follow unchanged as Codex wrote them.

## Publication gate (applies now, with no code changes)

Re-run these checks on any regenerated release HTML before posting:
1. The `INJECTED` payload parses as strict JSON (no NaN or Infinity).
2. No `</script` (in any case) and no `<!--` inside the data.
3. Weighting values are only `briggs` and `natural`.
4. Every expected PSF block is embedded (36 of 36 for the 24 Sep campaign set).

When posting:
- Upload only the HTML file: no `reports/` directory and no `psf/` directory
  beside it.
- Prefer a dedicated static HTTPS origin with `X-Content-Type-Options: nosniff`.

## Revised order and amendments (from the reconciliation)

1. **1a (Low):** HTML-safe JSON helper at make_report.py:929 and :1262. Escape
   only the variable fields at the innerHTML sinks: the data table (it can use
   `textContent`), the tooltip, and `h1_html`, `sub_html` and `note_html`.
   Keep the constant markup (`&eta;`, `<sub>`, `<strong>`).
2. **1b:** Validate weighting and profile keys at report build time, against
   **every** registered campaign, including revC/revD. Fail with a build error,
   never by silently dropping data.
3. **Phase 2** (release builds use only embedded payloads) before any CSP. Also
   move the PSF `querySelector` inside the try.
4. **Phase 3:** drop it, except the expected-ID and digest manifest.
5. **Phase 4** (CSP): optional. Compute the hash as the final build step and
   emit the policy only in release builds.
6. Also fix: the title `.replace()` after data injection (make_report.py:1263),
   and add `<!doctype html>`.

Tests to add:
- **Payload equivalence:** decode `INJECTED` and all PSF blocks from the old and
  new release builds and require them to be deep-equal.
- quickjs evaluation of the escaped serialization.
- quickjs DOM-stub test that a release page with a missing block creates no
  `script.src`.
- A CSP hash recomputed from the final bytes.
- TACC has no browser harness, so add one manual browser smoke test by bmason.

Implement in a separate worktree if a campaign stage is queued/running, per
`CLAUDE.md`. Preserve scientific calculations and existing report controls.

## Original Codex phases (backlog)

### 1. Close both injection paths

Owner scope: `curvegen/make_report.py`, `curvegen/export_psf_data.py`,
`curvegen/report_template.html`, focused report/export tests. Recommended effort:
high; Anthropic Claude Sonnet family / OpenAI GPT-6.1 coding family.

1. Add one JSON-for-HTML helper and use it in standalone and combined builds.
   Require standard JSON (`allow_nan=False`); escape `<`, `>`, `&`, U+2028 and
   U+2029 after serialization. Do not HTML-entity-encode the JSON.
2. Validate weighting enums and canonical profile-key structure at ingestion,
   using the actual existing key grammar. Reject malformed data with an actionable
   build error or existing explicit invalid-record handling; do not silently
   reinterpret scientific values.
3. Replace data-derived table HTML interpolation with DOM-created cells and
   `textContent`, particularly the `p.weighting` path. Audit other HTML sinks and
   keep constant scientific markup separate from variable text.

Acceptance: the serializer round-trips adversarial strings exactly without
creating additional HTML elements. Ingestion rejects invalid weighting and profile
keys; DOM rendering treats any remaining variable text literally and cannot
install event handlers. Valid existing data still renders and calculates normally. Test both
standalone and combined/release serialization. Include mixed-case script endings,
quotes, ampersands, Unicode separators and an inert element in weighting; browser
tests must exercise the table after JSON decoding, not just serialization.

Extend `tests/test_report_release.py`, `tests/test_export_psf.py` and relevant DOM
checks. Run focused existing `test_report_standalone`, `test_report_provenance`,
`test_report_slots`, `test_report_calculator`, `test_report_baseline_ranking` and
`test_psf_report_metrics` suites under the repository's documented test environment.
Use `/work2/10240/bmason72/stampede3/casaenv/bin/casapy -m unittest` with the
selected `tests.test_*` modules; system Python lacks the required NumPy stack.

### 2. Make release PSF loading fail closed

Owner scope: release metadata and embedder in `make_report.py`, PSF loader in the
template, release/standalone tests. Recommended effort: medium; Claude Sonnet /
GPT-6.1 coding family.

Add an explicit release inline-only flag. If its expected inline block is missing,
show the existing unavailable-data UI without creating a script element or making
a request. Preserve the non-release local-file fallback. Validate each block ID
against its campaign and allowed subarray; reject duplicates and unexpected IDs,
and HTML-escape the attribute. Check required coverage explicitly.

Acceptance: all 36 expected blocks in the reviewed baseline still load. Missing,
duplicate, mismatched and malformed IDs produce deterministic build failures or
clear unavailable-data behavior. Browser instrumentation observes zero sibling
script requests for release reports, including missing-block cases.

### 3. Bound payloads and sanitize public metadata

Owner scope: embedder, browser decompression/cache, provenance/error handling and
release artifact checks. Recommended effort: medium; Claude Sonnet / GPT-6.1.

Define per-block and total compressed/decoded size budgets from the reviewed
baseline and a documented growth allowance. Validate profile shapes and finite
numeric values. Bound streamed decompression before collecting the complete text;
consider a bounded cache if memory measurements justify it. Generate a release
manifest containing expected IDs, byte counts and payload digests and verify it
during artifact audit; hashes document integrity, not authenticity of a compromised
build. Replace raw exceptions in public payloads with sanitized status codes.

Acceptance: the current baseline fits the declared budgets; oversized or invalid
payloads fail predictably. Corruption is detected, the page remains responsive,
and public output contains no unintended machine paths or credentials. Inspect
both visible text and decoded embedded data.

### 4. Add optional CSP and prepare publication checks

Owner scope: final artifact generation and deployment guidance. Recommended effort:
high for policy design/browser validation, medium for implementation; Claude
Sonnet/Opus family / GPT-6.1 or GPT-6 frontier family.

Generate any inline-script SHA-256 CSP allowance from the finalized script bytes
after all data/template replacements. Do not allow executable scripts through
`unsafe-inline`. Account explicitly for existing inline styles and test all page
features before tightening style policy. Restrict script/network/object/base
capabilities as appropriate to an inline-only static release. Configure
`frame-ancestors` through host headers if needed; a meta policy cannot supply it.

Acceptance: controls, calculator, plots, hover details and all PSF panels work
without CSP violations; adversarial script/handler fixtures are blocked. Verify
actual HTTPS response headers, MIME type, `nosniff` and policy on the selected
dedicated unauthenticated origin. Publish only the intended HTML after authorization;
this plan does not authorize deployment.

### Final validation

Regenerate the release after fixes. Record new size, SHA-256, exact source state
and build provenance; repeat parser, expected-ID, strict JSON and decoded-data
disclosure checks. Run the focused suites once changes stabilize, then perform a
browser smoke test and the adversarial checks above. Report vulnerabilities fixed
separately from optional hardening completed or deferred, with explicit residual
hosting assumptions. No malicious test payload should enter the production artifact.
