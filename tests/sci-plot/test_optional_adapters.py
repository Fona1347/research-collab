"""Offline tests for the optional, explicitly selected demo adapters."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

from sci_plot import verify_bundle
from sci_plot.errors import DataError
from sci_plot.fields import load_comsol_polarization


def load_demo():
    script = Path(__file__).resolve().parents[2] / "skills/sci-plot/scripts/demo_workflow.py"
    spec = importlib.util.spec_from_file_location("_demo", script)
    demo = importlib.util.module_from_spec(spec)
    original = sys.path[:]
    try:
        spec.loader.exec_module(demo)
    finally:
        sys.path[:] = original
    return demo


class OptionalAdapters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = load_demo()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / "sample.npz"
        self.data = dict(x_m=np.array([0, 1, 0, 1, 1]) * 1e-9,
                         z_m=np.array([0, 0, 2, 2, 2]) * 1e-9,
                         tau=np.array([0., 2.]),
                         P1=np.array([[0]*5, [1, 2, 3, 4, 4]]),
                         P2=np.array([[0]*5, [4, 3, 2, 1, 1]]))

    def test_time_layouts_and_units(self):
        for times in [self.data["tau"], np.repeat(self.data["tau"][:, None], 5, axis=1)]:
            with self.subTest(shape=times.shape):
                np.savez(self.path, **{**self.data, "tau": times})
                field = load_comsol_polarization(self.path, time_index=1)
                np.testing.assert_allclose(field.x, [0, 1])
                np.testing.assert_allclose(field.y, [0, 2])
                np.testing.assert_equal(field.values["u"], [[1, 2], [3, 4]])
                np.testing.assert_equal(field.values["v"], [[4, 3], [2, 1]])
                self.assertEqual(field.metadata["time_value"], 2.)
                self.assertEqual(field.metadata["units"]["u"], "P/P0")
                self.assertEqual(field.metadata["duplicates_removed"], 1)

    def test_inconsistent_time_or_conflicting_duplicates(self):
        for change in (dict(tau=np.array([[0]*5, [1, 1, 2, 1, 1]])),
                       dict(P1=np.array([[0]*5, [1, 2, 3, 4, 5]]))):
            np.savez(self.path, **{**self.data, **change})
            with self.assertRaises(DataError):
                load_comsol_polarization(self.path, time_index=1)

    def test_field_exports_are_distinct_and_read_only(self):
        np.savez(self.path, **self.data, y_m=self.data["z_m"], t=self.data["tau"],
                 vx=self.data["P1"], vy=self.data["P2"])
        original = self.path.read_bytes()
        for polar, stem, unit in [(True, "comsol-existing", "nm"), (False, "field-existing", "mm")]:
            manifest = self.demo.field_demo(self.root, self.path, polarization=polar)
            self.assertEqual(manifest.name, stem + ".manifest.json")
            self.assertTrue(verify_bundle(manifest)["valid"])
            info = json.loads(manifest.read_text(encoding="utf8"))["provenance"]
            self.assertEqual(info["new_solves"], 0)
            self.assertEqual(info["fields"][0]["time_index"], 1)
            self.assertEqual(info["fields"][0]["units"]["x"], unit)
        self.assertEqual(self.path.read_bytes(), original)

    def test_selected_helper_only_and_hash_bound_export(self):
        helper = self.root / "scripts/easyplot_py.py"
        helper.parent.mkdir()
        helper.write_text("from matplotlib import rc_context as publication_context\n", encoding="utf8")
        table = self.root / "sample.csv"
        table.write_text("time,response\n0,1\n1,2\n", encoding="utf8")
        before = sys.path[:]
        manifest = self.demo.easyplot_demo(self.root, self.root, table)
        self.assertEqual(sys.path, before)
        self.assertTrue(verify_bundle(manifest)["valid"])
        helper.write_text("# changed\n", encoding="utf8")
        self.assertFalse(verify_bundle(manifest)["valid"])

    def test_missing_helper_does_not_fall_back_to_an_installed_module(self):
        with self.assertRaises(FileNotFoundError):
            self.demo.easyplot_demo(self.root, self.root, self.path)
