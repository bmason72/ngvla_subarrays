"""Tests for the ngECT PPoly export.

Run from the repository root:

    python3 -m unittest tests.test_export_ngect
"""

import json
import math
import os
import sys
import tempfile
import unittest

import numpy as np
from scipy.interpolate import PPoly

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sa_select import export_ngect
from sa_select.curves import CurveLibrary, CurveSample, SubarrayInfo


class TestNgectExport(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out_dir = cls.tmp.name
        cls.stats = export_ngect.export_all(output_dir=cls.out_dir)
        cls.lib = CurveLibrary()
        cls.libs = {rev: CurveLibrary.for_config(rev, "track")
                    for rev in export_ngect.RELEASED_TRACK_CAMPAIGNS}
        cls.datas = {}
        for rev in export_ngect.RELEASED_TRACK_CAMPAIGNS:
            path = export_ngect.default_output_path(rev, cls.out_dir)
            with open(path) as handle:
                cls.datas[rev] = json.load(handle)
        cls.data = cls.datas["revF"]
        cls.measured_names = [
            name for name in cls.lib.names() if cls.lib.samples.get(name)
        ]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _entries(self, rev):
        lib = self.libs[rev]
        for name in lib.names():
            if lib.samples.get(name):
                yield name, export_ngect.export_key(lib.subarrays[name])

    def test_dataless_offered_subarrays_are_skipped_and_recorded(self):
        # Offered subarrays with zero tabulated curve samples are skipped by
        # build_export (offered before their campaign sweep has run).  The
        # packaged data may have none right now, so build a fixture: a real
        # measured subarray plus a second offered subarray with its samples
        # removed.  Independent of campaign state.
        dataless = "spiral"
        self.assertIn(dataless, self.lib.subarrays)
        lib = CurveLibrary.from_tables(
            subarrays={"core": self.lib.subarrays["core"],
                       dataless: self.lib.subarrays[dataless]},
            samples={"core": self.lib.samples["core"], dataless: []},
        )
        self.assertFalse(lib.samples.get(dataless))
        data, _ = export_ngect.build_export(lib)
        self.assertNotIn(dataless, data)
        self.assertIn("core", data)
        meta = data["_meta"]
        self.assertEqual(meta["skipped_subarrays"], [dataless])
        self.assertIn("skipped_subarrays_reason", meta)

    def test_meta_skipped_subarrays_empty_when_nothing_skipped(self):
        # A real, fully-measured subarray (from the packaged library) in
        # isolation: nothing to skip, so _meta must show it empty.
        lib = CurveLibrary.from_tables(
            subarrays={"core": self.lib.subarrays["core"]},
            samples={"core": self.lib.samples["core"]},
        )
        data, _ = export_ngect.build_export(lib)
        self.assertEqual(data["_meta"]["skipped_subarrays"], [])
        self.assertNotIn("skipped_subarrays_reason", data["_meta"])
        self.assertIn("core", data)

    def test_some_samples_but_no_natural_anchor_still_raises(self):
        # Distinguishes genuine data corruption (some samples tabulated, but
        # not exactly one natural-untapered ok sample) from the legitimate
        # "zero samples yet" skip case: this must keep raising.
        lib = CurveLibrary.from_tables(
            subarrays={
                "broken": SubarrayInfo(
                    name="broken", components="broken", n_ant=50,
                    b_min_m=10.0, b_max_m=1000.0, las_coeff=0.8,
                ),
            },
            samples={
                "broken": [
                    CurveSample(subarray="broken", resolution=0.05, eta=1.5,
                                weighting="briggs", skirt=0.05, robust=0.5,
                                taper=None, freq_orig=30.0, source="t",
                                note=""),
                ],
            },
        )
        with self.assertRaisesRegex(ValueError, "0 natural untapered ok samples"):
            export_ngect.build_export(lib)

    def test_default_files_exist_with_expected_names(self):
        for rev in ("revF", "revD", "revC"):
            self.assertTrue(os.path.basename(
                export_ngect.default_output_path(rev)).startswith("ngect_subarray_data_"))
        self.assertTrue(export_ngect.default_output_path("revF").endswith(
            "ngect_subarray_data_revf_track.json"))
        for rev in export_ngect.RELEASED_TRACK_CAMPAIGNS:
            self.assertTrue(os.path.exists(export_ngect.default_output_path(rev)))
        self.assertFalse(os.path.exists(
            os.path.join(export_ngect.DATA_DIR, "ngect_subarray_data.json")))

    def test_legacy_reader_emulation_all_campaigns(self):
        # What ngVLA_sensitivity_calculator.py does with a Stroh entry.
        for rev, data in self.datas.items():
            self.assertIn("_meta", data)
            n = 0
            for key, entry in data.items():
                if key == "_meta":
                    continue
                n += 1
                with self.subTest(rev=rev, key=key):
                    for f in export_ngect.LEGACY_FIELDS:
                        self.assertIn(f, entry)
                    self.assertEqual(entry["spline_type"], "cubic")
                    spl = PPoly(*entry["spline_params"])
                    lo, hi = entry["domain_log10_theta_mas"]
                    x_nat = math.log10(entry["theta_nat_30_GHz"])
                    if lo <= x_nat <= hi:
                        # Engine curve itself is 1.0237 here for revC mid+long (capped
                        # array; min-eta envelope sits slightly above natural at the
                        # native beam), so allow 3 percent rather than 2.
                        self.assertAlmostEqual(float(spl(x_nat)), 1.0, delta=0.03)
            self.assertEqual(n, len(list(self._entries(rev))))

    def test_all_subarrays_present_and_flat_fields(self):
        for rev, data in self.datas.items():
            lib = self.libs[rev]
            for name, key in self._entries(rev):
                with self.subTest(rev=rev, subarray=name):
                    self.assertIn(key, data)
                    entry = data[key]
                    self.assertEqual(entry["sa_name"], name)
                    self.assertNotIn("curves", entry)
                    self.assertEqual(entry["beam_convention"], "geometric_mean_fwhm_mas")
                    cap = lib.subarrays[name].beam_cap_arcsec
                    if cap is None:
                        self.assertNotIn("beam_cap_arcsec_30ghz", entry)
                    else:
                        self.assertEqual(entry["beam_cap_arcsec_30ghz"], cap)
                    for f in export_ngect.CURVE_FIELDS:
                        self.assertIn(f, entry)

    def test_imaging_fields_only_in_rev_f(self):
        for rev, data in self.datas.items():
            for key, entry in data.items():
                if key == "_meta":
                    continue
                img = [f for f in entry if f.endswith("_img")]
                with self.subTest(rev=rev, key=key):
                    if rev == "revF":
                        self.assertEqual(
                            sorted(img),
                            sorted(f + "_img" for f in export_ngect.CURVE_FIELDS))
                    else:
                        self.assertEqual(img, [])

    def test_meta_added_fields_match_entries(self):
        for rev, data in self.datas.items():
            actual = set()
            for key, entry in data.items():
                if key != "_meta":
                    actual |= set(entry) - set(export_ngect.LEGACY_FIELDS)
            with self.subTest(rev=rev):
                self.assertEqual(set(data["_meta"]["added_fields"]), actual)
                self.assertEqual(data["_meta"]["legacy_fields"],
                                 list(export_ngect.LEGACY_FIELDS))
                self.assertEqual(data["_meta"]["rev"], rev)

    def test_strip_to_legacy(self):
        for rev, data in self.datas.items():
            stripped = export_ngect.strip_to_legacy(data)
            with self.subTest(rev=rev):
                self.assertNotIn("_meta", stripped)
                self.assertEqual(len(stripped), len(data) - 1)
                for key, entry in stripped.items():
                    self.assertEqual(set(entry), set(export_ngect.LEGACY_FIELDS))
                    self.assertEqual(entry["spline_params"],
                                     data[key]["spline_params"])

    def test_legacy_only_cli_writes_stripped_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            export_ngect.main(["--rev", "revD", "--output-dir", tmp, "--legacy-only"])
            files = os.listdir(tmp)
            self.assertEqual(files, ["ngect_subarray_data_revd_track.json"])
            with open(os.path.join(tmp, files[0])) as handle:
                d = json.load(handle)
            self.assertNotIn("_meta", d)
            for entry in d.values():
                self.assertEqual(set(entry), set(export_ngect.LEGACY_FIELDS))

    def test_key_naming_rule(self):
        for rev in self.datas:
            keys = [k for _, k in self._entries(rev)]
            self.assertEqual(len(keys), len(set(keys)))
        self.assertIn("spiral+core", self.datas["revF"])
        self.assertNotIn("core+spiral", self.datas["revF"])
        self.assertEqual(self.datas["revF"]["spiral+core"]["sa_name"], "core+spiral")
        self.assertIn("coreInner", self.datas["revF"])
        self.assertEqual(self.datas["revF"]["coreInner"]["sa_name"], "core-inner")
        self.assertIn("spiral+outerCore", self.datas["revF"])
        self.assertIn("mid+spiral+outerCore", self.datas["revF"])
        self.assertIn("spiral+core", self.datas["revD"])
        self.assertIn("spiral+core", self.datas["revC"])

    def test_duplicate_export_keys_raise(self):
        a = self.lib.subarrays["core"]
        b = self.lib.subarrays["spiral"]
        from dataclasses import replace
        b2 = replace(b, calc_name="core")
        lib = CurveLibrary.from_tables(
            subarrays={"core": a, "spiral": b2},
            samples={"core": self.lib.samples["core"],
                     "spiral": self.lib.samples["spiral"]})
        with self.assertRaisesRegex(ValueError, "export key"):
            export_ngect.build_export(lib)

    def test_meta_documents_conventions(self):
        for rev, data in self.datas.items():
            meta = data["_meta"]
            with self.subTest(rev=rev):
                self.assertEqual(meta["generator"], "sa_select/export_ngect.py")
                self.assertEqual(meta["beam_cap_units"], "arcsec at 30 GHz")
                self.assertIn("geometric-mean FWHM", meta["eta_definition"])
                self.assertIn("quadrature-sum", meta["eta_definition"])
                self.assertIn("3-D |B|", meta["eta_definition"])
                self.assertIn("unverified", meta["eta_definition"])
                self.assertIn("scipy PPoly [c, x]", meta["spline_convention"])
                self.assertIn("key_naming", meta)

    def test_core_native_theta_uses_geometric_mean_convention(self):
        theta = self.data["core"]["theta_nat_30_GHz"]
        self.assertGreaterEqual(theta, 700.0)
        self.assertLessEqual(theta, 720.0)

    def test_native_theta_matches_loaded_natural_untapered_samples(self):
        for rev, data in self.datas.items():
            for name, key in self._entries(rev):
                with self.subTest(rev=rev, subarray=name):
                    self.assertAlmostEqual(
                        data[key]["theta_nat_30_GHz"],
                        export_ngect.theta_nat_30_ghz_mas(self.libs[rev], name),
                        places=9,
                    )

    def test_splines_reproduce_export_dense_curves(self):
        for rev, data in self.datas.items():
            worst = 0.0
            lib = self.libs[rev]
            for name, key in self._entries(rev):
                curve_keys = [export_ngect.CURVE_POINT_SOURCE]
                if rev == "revF":
                    curve_keys.append(export_ngect.CURVE_IMAGING)
                for curve_key in curve_keys:
                    with self.subTest(rev=rev, subarray=name, curve=curve_key):
                        curve = export_ngect.build_export_curve(lib, name, curve_key)
                        curve_json = export_ngect.curve_fields(data[key], curve_key)
                        c, x = curve_json["spline_params"]
                        self.assertEqual(len(c), 4)
                        self.assertTrue(all(len(row) == len(x) - 1 for row in c))
                        self.assertEqual(curve_json["n_knots"], len(x))
                        self.assertTrue(all(math.isfinite(v) for v in x))
                        self.assertTrue(np.all(np.diff(np.asarray(x, dtype=float)) > 0))

                        domain = curve_json["domain_log10_theta_mas"]
                        self.assertEqual(domain, [x[0], x[-1]])
                        self.assertLess(domain[0], domain[1])

                        spline = PPoly(np.asarray(c, dtype=float), np.asarray(x, dtype=float))
                        fitted = spline(curve.log10_theta_mas)
                        rel = np.abs(fitted - curve.eta) / curve.eta
                        max_rel = float(np.max(rel))
                        worst = max(worst, max_rel)
                        self.assertLess(max_rel, 0.01)
                        self.assertGreaterEqual(float(np.min(fitted)), 0.99 * float(np.min(curve.eta)))
                        self.assertAlmostEqual(curve_json["eta_min"], float(np.min(curve.eta)))
                        self.assertAlmostEqual(curve_json["eta_max"], float(np.max(curve.eta)))
            self.assertAlmostEqual(self.stats[rev].max_relative_error, worst)

    def test_current_no_strict_imaging_domains_are_marked_as_relaxed_fallbacks(self):
        fallback_names = {
            "mid+long",
            "spiral+mid+long",
            "main+long",
            "long+mid+spiral+core-outer",
        }
        for name, key in self._entries("revF"):
            with self.subTest(subarray=name):
                policy = self.data[key]["selection_policy_img"]
                if name in fallback_names:
                    self.assertEqual(policy, export_ngect.POLICY_RELAXED_FALLBACK)
                else:
                    self.assertEqual(policy, export_ngect.POLICY_STRICT)

    def test_dropped_spans_cover_relaxed_and_out_of_run_points(self):
        core_spiral = self.data["spiral+core"]["dropped_spans_log10_theta_mas_img"]
        self.assertTrue(core_spiral)
        long_point = self.data["long"]["dropped_spans_log10_theta_mas"]
        self.assertTrue(long_point)
        for span in core_spiral + long_point:
            self.assertEqual(len(span), 2)
            self.assertTrue(all(math.isfinite(v) for v in span))
            self.assertLessEqual(span[0], span[1])


if __name__ == "__main__":
    unittest.main()
