"""
Regression test for the 24 Sep 2026 report-rendering bug (docs/worklog/spiral-plus.md):
report_template.html's JS `SLOT` map (name -> `--s-*` CSS variable) and the
`--s-*` variables in each `:root`-family theme block are hand-maintained lists
that must stay in sync with make_report.ORDER.  When a subarray was added to
ORDER without a matching SLOT entry, a bare `SLOT[name].slice(3)` dereference
in the LAS-line drawing code threw a TypeError and aborted renderAll() partway
through, silently blanking every chart after the imaging curve.

This test parses report_template.html as text (it is not run through a JS
engine here; the quickjs stub-DOM harness at
/work2/10240/bmason72/stampede3/runjs_harness.py covers actual execution) and
checks the two invariants that bug violated, plus a cheap regex guard against
the exact unguarded-dereference pattern coming back.

Run from the repository root:

    python3 -m unittest tests.test_report_slots
"""

import os
import re
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CURVEGEN = os.path.join(REPO, "curvegen")
sys.path.insert(0, CURVEGEN)

import make_report as mr  # noqa: E402

TEMPLATE_PATH = os.path.join(CURVEGEN, "report_template.html")


def _read_template():
    with open(TEMPLATE_PATH, "r") as f:
        return f.read()


def _parse_slot_map(html):
    """{name: '--s-...'} from the JS `const SLOT = {...};` object literal."""
    m = re.search(r"const SLOT = \{(.*?)\};", html, re.S)
    assert m, "could not find `const SLOT = {...};` in report_template.html"
    body = m.group(1)
    return dict(re.findall(r'"([^"]+)"\s*:\s*"(--s-[\w-]+)"', body))


def _theme_blocks(html):
    """Every {...} block (as raw text) that defines --s-core, i.e. every
    `:root`-family theme block a series color must be repeated in."""
    blocks = []
    for m in re.finditer(r"\{([^{}]*--s-core:[^{}]*)\}", html):
        blocks.append(m.group(1))
    return blocks


class TestReportSlotMap(unittest.TestCase):

    def setUp(self):
        self.html = _read_template()
        self.slot = _parse_slot_map(self.html)
        self.theme_blocks = _theme_blocks(self.html)
        # sanity: the four known theme blocks (default :root, prefers-color-
        # scheme dark, [data-theme=light], [data-theme=dark]) are all present
        self.assertEqual(len(self.theme_blocks), 4,
                          "expected 4 theme blocks defining --s-core, found %d "
                          "-- a theme block may have been added/removed"
                          % len(self.theme_blocks))

    def test_every_order_name_has_a_slot(self):
        missing = [n for n in mr.ORDER if n not in self.slot]
        self.assertFalse(
            missing,
            "make_report.ORDER name(s) with no SLOT entry in "
            "report_template.html: %r -- this reproduces the 24 Sep 2026 "
            "renderAll() abort (see docs/worklog/spiral-plus.md)" % missing)

    def test_every_slot_var_defined_in_every_theme_block(self):
        for name, var in self.slot.items():
            for i, block in enumerate(self.theme_blocks):
                self.assertIn(
                    var + ":", block,
                    "SLOT[%r] = %r is not defined in theme block #%d -- "
                    "every --s-* var used by SLOT must be set in all 4 "
                    "theme blocks" % (name, var, i))

    def test_no_bare_slot_bracket_dot_dereference(self):
        # The exact pattern that threw: `SLOT[<ident>].<something>` with no
        # guard on the same token.  The fixed code only ever reads SLOT[name]
        # into a local (`const v = SLOT[name];`) or uses it inside a ternary
        # condition (`SLOT[name] ? ... `), never dereferences the bracket
        # expression directly with a trailing `.`.
        bare = re.findall(r"SLOT\[[^\]]+\]\.\w", self.html)
        self.assertFalse(
            bare, "bare `SLOT[name].` dereference(s) found (unguarded for "
            "missing entries): %r" % bare)


if __name__ == "__main__":
    unittest.main()
