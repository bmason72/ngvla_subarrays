# Release HTML security review

> **Superseded ratings (1 Oct 2026).**
> [The reconciliation](release-report-security-reconciliation.md) is
> authoritative. V1 and V2 are confirmed but lowered to **Low**, because they
> need write access to build inputs. Nothing blocks publication. The resource-limit
> hardening is recommended for dropping.

Review date: 2026-10-01. Scope: the most recent release report,
`curvegen/reports/ngvla-curves-release.html`, and the current working-tree
generator/template. This review did not publish the report or modify code.

The inspected artifact contains no identified malicious content or credential
material. Two conditional stored-XSS vulnerabilities exist in the generator:
someone able to alter build inputs could cause a regenerated report to execute
JavaScript in visitors' browsers. These are medium severity under the current
trusted-local-input workflow, with high potential impact on a shared web origin.
No anonymous remote attack against the current immutable artifact was
demonstrated. Recommend fixing both before regenerating the report for public
publication; they become particularly relevant when accepting external data.

## Artifact and checks

| Property | Result |
|---|---|
| Size | 57,364,083 bytes |
| SHA-256 | `92c9e683a143d6cb4bfd216e4bc810b1885cd77c6b19f20b9a73560a0d81b5c2` |
| Embedded provenance | Generated `2026-09-24T18:15:40-05:00`; Git `99cfc9048fd595a38494613cd959f03790d442c2-dirty` |
| Campaigns | Rev F/D/C track; 18/9/9 displayed subarrays |
| Script inventory | 36 inert `text/plain` PSF blocks; one executable inline script; no external script tags |
| PSF coverage | All 36 expected campaign/subarray IDs present |
| PSF gzip bytes | 30,441,008 total |
| PSF decoded JSON bytes | 98,458,736 total; largest individual payload 5,743,207 |

The main payload and all embedded PSF payloads decoded with Python's JSON parser.
That inventory check did not explicitly reject Python's nonstandard numeric
constants and does not prove that the main payload is strictly finite JSON.
The generator's PSF embedder rejects such constants explicitly. Heuristic scans
found zero matches in the checked local
path, email, credential-marker and embedded script-termination categories. This
is evidence about those patterns, not assurance that every possible secret was
excluded. Public scientific data, Git provenance and the build timezone are
intentional disclosures; the dirty signature means HEAD alone does not identify
the exact source tree used to build this artifact.

Checks were static source review, HTML/parser inventory, JSON/gzip decoding and
inert reproductions of script breakout and weighting-to-HTML insertion. No live JavaScript attack, browser integration
test, deployed-host inspection or HTTP-header test was performed. These
documentation-only changes did not require running the software test suite.

## Findings requiring code fixes

### V1 — JSON can terminate its enclosing script (medium, conditional)

`curvegen/make_report.py:930` and `:1262` insert `json.dumps(data)` directly into
the executable script at `curvegen/report_template.html:467`. JSON escaping
does not escape the HTML parser's `</script>` terminator. A string containing
that terminator can end the script and introduce attacker-controlled markup.

There is a concrete release data path: `curvegen/export_psf_data.py:224-234`
accepts any string profile key, retains it at `:257`, and
`curvegen/make_report.py:630-637` includes the key in the main metric payload.
A valid profile key containing
`</script><script type='text/plain' id='audit-marker'>INERT</script><script>`
passed profile validation and metric derivation. Replacing the template's data
marker using the current serialization pattern caused Python's HTML parser to
recognize an additional inert script element. No JavaScript was executed.

Prerequisite: an attacker can modify captured profile JSONL or another string
build input before report regeneration. Impact: arbitrary JavaScript in the
published page's origin, including page tampering and access to whatever that
origin exposes to JavaScript. There is no report endpoint accepting these inputs
from website visitors.

Use one HTML-safe JSON serializer for both generation paths: serialize with
`allow_nan=False`, then escape `<` as `\u003c`; also escape `>`, `&`, U+2028 and
U+2029 consistently. Do not use `html.escape` on JSON inside script raw text.

### V2 — CSV weighting reaches an HTML sink (medium, conditional)

`curvegen/make_report.py:715` reads the CSV `weighting` string;
`sample_from_row` at `:161-163` preserves it, and `:724` retains the display
sample. `curvegen/report_template.html:2536` interpolates `p.weighting` into a
table-row string assigned to `innerHTML` at `:2541`.

Prerequisite: an attacker can change a suitable curve CSV row before generation.
An inert span passed through `sample_from_row` and became a parsed HTML element
in a reproduction of this table's rendering pattern. An event handler in the same
markup path could execute in a browser. This is a distinct DOM injection path and survives the V1
serialization fix: decoding restores the string before the HTML sink uses it.
Names drawn from the generator's fixed subarray list are not freely controlled
through this same path.

Validate weighting against the supported enum at ingestion and construct dynamic
table cells with DOM APIs and `textContent`. Apply the same principle to other
data-derived HTML sinks; retain audited constant scientific markup where needed.
See the [OWASP DOM XSS prevention guidance](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html).

## Hardening and operational limits

* **Executable PSF fallback:** `report_template.html:489-535` loads a relative
  sibling `.js` script if an inline payload is missing. All expected blocks are
  present in this artifact, so that fallback is dormant. A missing or mismatched
  block in a future release could execute content supplied by the hosting origin.
  Make release mode inline-only and fail closed; preserve intentional local
  legacy behavior for non-release reports.
* **No CSP protection:** the page has no embedded Content Security Policy. A
  narrowly scoped policy can reduce injection impact, but it is defense in depth
  and cannot substitute for V1/V2 fixes. The hosting headers are unreviewed.
* **Resource limits:** the loader inflates payloads without an explicit decoded
  byte limit and caches parsed data. The measured sizes above can already consume
  substantial browser memory; modified inputs could amplify this. This is low
  availability risk under trusted input, not a demonstrated remote DoS. Add
  build-time budgets, schema checks and bounded inflation.
* **PSF identity/integrity:** IDs are inserted without canonical-ID validation or
  HTML attribute escaping (`make_report.py:1179-1195`). The wrapper regex excludes
  literal double quotes and rejects backslash escapes, and gzip/base64 protects
  payload bodies; no attribute injection was demonstrated. Validate expected IDs,
  duplicates and coverage, escape attributes, and record an integrity manifest.
* **Error disclosures:** geometry error strings and provenance enter the main
  payload (`make_report.py:756-768`). No sensitive path was found in this artifact;
  release failures should expose a sanitized status instead of raw exception text.

Subprocess calls use argument lists without a shell. Registry paths can reference
absolute or parent-relative files, but changing that trusted local registry is
not a remote attack surface in the static report. Build provenance is HTML escaped
at `make_report.py:981-982`. PSF bodies are JSON-validated and gzip/base64 encoded;
their JSON strings cannot directly terminate their inert script blocks.

For publication, use HTTPS on a dedicated unauthenticated static origin, and upload
only the intended HTML file. Do not expose the repository or a reports directory
containing unrelated sidecars. Configure HTML MIME type, `X-Content-Type-Options:
nosniff`, and an appropriate CSP where the host supports headers. If frame
embedding should be prohibited, `frame-ancestors` must be an HTTP header: it is
not supported in a meta policy ([MDN](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors)).

Implementation and acceptance criteria are in
[the remediation plan](../plans/release-report-security-plan.md).
