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
from sci_plot.fields import load_npz_field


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
        self.data = dict(col=np.array([0, 1, 0, 1, 1]) * 1e-3,
                         row=np.array([0, 0, 2, 2, 2]) * 1e-3,
                         step=np.array([0., 2.]),
                         a=np.array([[0]*5, [1, 2, 3, 4, 4]]),
                         b=np.array([[0]*5, [4, 3, 2, 1, 1]]))

    def read_field(self, axis=0):
        return load_npz_field(
            self.path, x="col", y="row", fields={"u": "a", "v": "b"},
            time_key="step", time_index=1, time_axis=axis, coordinate_scale=1e3,
            units={"x": "mm", "y": "mm", "u": "V", "v": "V"}, duplicate="identical",
        )

    def test_time_layouts_and_units(self):
        for axis in (0, 1):
            for times in [self.data["step"], np.repeat(self.data["step"][:, None], 5, axis=1)]:
                with self.subTest(axis=axis, shape=times.shape):
                    arrays = dict(self.data, step=times)
                    np.savez(self.path, **{k: v.T if axis else v for k, v in arrays.items()})
                    field = self.read_field(axis)
                    np.testing.assert_allclose(field.x, [0, 1])
                    np.testing.assert_allclose(field.y, [0, 2])
                    np.testing.assert_equal(field.values["u"], [[1, 2], [3, 4]])
                    np.testing.assert_equal(field.values["v"], [[4, 3], [2, 1]])
                    self.assertEqual(field.metadata["time_value"], 2.)
                    self.assertEqual(field.metadata["units"]["u"], "V")
                    self.assertEqual(field.metadata["duplicates_removed"], 1)

    def test_no_implicit_frame_scaling_or_normalization(self):
        np.savez(self.path, **self.data)
        mapping = dict(x="col", y="row", fields={"value": "a"}, time_key="step",
                       duplicate="identical", units={"value": "a.u."})
        with self.assertRaises(DataError):
            load_npz_field(self.path, **mapping)
        first = load_npz_field(self.path, **mapping, time_index=0)
        np.testing.assert_equal(first.values["value"], np.zeros((2, 2)))
        last = load_npz_field(self.path, **mapping, time_index=1)
        np.testing.assert_allclose(last.x, [0, .001])
        np.testing.assert_equal(last.values["value"], [[1, 2], [3, 4]])

    def test_inconsistent_time_or_conflicting_duplicates(self):
        for change in (dict(step=np.array([[0]*5, [1, 1, 2, 1, 1]])),
                       dict(a=np.array([[0]*5, [1, 2, 3, 4, 5]]))):
            np.savez(self.path, **{**self.data, **change})
            with self.assertRaises(DataError):
                self.read_field()

    def test_velocity_example_is_read_only(self):
        np.savez(self.path, x_m=self.data["col"], y_m=self.data["row"], t=self.data["step"],
                 vx=self.data["a"], vy=self.data["b"])
        original = self.path.read_bytes()
        manifest = self.demo.field_demo(self.root, self.path)
        self.assertEqual(manifest.name, "field-existing.manifest.json")
        self.assertTrue(verify_bundle(manifest)["valid"])
        info = json.loads(manifest.read_text(encoding="utf8"))["provenance"]
        self.assertEqual(info["new_solves"], 0)
        self.assertEqual(info["fields"][0]["time_index"], 1)
        self.assertEqual(info["fields"][0]["units"]["x"], "mm")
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
