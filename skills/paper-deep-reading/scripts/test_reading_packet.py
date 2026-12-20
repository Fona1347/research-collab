"""Synthetic cross-domain checks. Never open the network or user files."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

from reading_packet import digest, packet, read

SCRIPT = Path(__file__).with_name("reading_packet.py")


class Reading(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        (self.root/"data.md").write_text("Traffic\nSite A\nCounts\nUncertainty\n", encoding="utf-8")
        self.a = dict(id="R1", title="Synthetic traffic counts", doi="10.1234/test",
                      depth="deep", scope="sections", takeaway="weekday effect", limitation="one street only",
                      methods="manual count", countercheck="road closure on Sunday", body="data.md",
                      identity_check="compared source record", ranges=[[2, 3]],
                      findings=[dict(locator="Site A, counts", basis="text", lines=[2, 3], observation="weekend lower")])

    def test_body_scope(self):
        out = packet(self.root, [self.a])
        self.assertEqual(digest(out["data"]), out["sha256"])
        rec = out["data"]["readings"][0]
        self.assertNotIn("body", rec)
        self.assertEqual(rec["material"]["lines"], 4)
        self.assertNotIn("identity_check", rec["material"])
        self.assertNotIn(str(self.root), str(out))

    def test_skim_and_upgrade(self):
        r = dict(id="R2", title="A regional survey", depth="skim", scope="abstract",
                 findings=[dict(basis="abstract", locator="Abstract", observation="mentions survey")],
                 limitation="abstract only", takeaway="inspect sample")
        self.assertEqual(len(packet(self.root, [self.a, r])["data"]["readings"]), 2)
        for mod in (dict(depth="deep"), dict(scope="complete"), dict(findings=self.a["findings"])):
            with self.assertRaises(ValueError):
                packet(self.root, [{**r, **mod}])

    def test_audit_coefficients_are_not_enough(self):
        r = {**self.a, "depth": "audit", "judgment": "qualified"}
        with self.assertRaises(ValueError):
            packet(self.root, [r])
        r["controls"] = dict(identity="checked version", measurement="raw counts", comparator="same window",
                             confound="road works", external="no independent sample", reproducibility="counts pending")
        packet(self.root, [r])
        for field in r["controls"]:
            bad = deepcopy(r)
            del bad["controls"][field]
            with self.assertRaises(ValueError):
                packet(self.root, [bad])

    def test_figures(self):
        f = self.a["findings"][0]
        f.update(basis="figure")
        with self.assertRaises(ValueError):
            packet(self.root, [self.a])
        f.update(image="panel.png", visual_check="y axis reports cars per hour")
        (self.root/"panel.png").write_bytes(b"not an image")
        with self.assertRaises(ValueError):
            packet(self.root, [self.a])
        (self.root/"panel.png").write_bytes(b"\x89PNG\r\n\x1a\nfixture")
        self.assertIn("image_sha256", packet(self.root, [self.a])["data"]["readings"][0]["findings"][0])

    def test_short_reading_still_needs_body_evidence(self):
        r = {k: v for k, v in self.a.items() if k not in {"methods", "countercheck"}}
        r["depth"] = "skim"
        packet(self.root, [r])
        r["findings"] = [dict(basis="abstract", locator="Abstract", observation="mentions counts")]
        with self.assertRaisesRegex(ValueError, "no body evidence"):
            packet(self.root, [r])

    def test_unfinished_catalog(self):
        directory = self.root/"raw/literature/draft"
        directory.mkdir(parents=True)
        r = {k: v for k, v in self.a.items() if k != "body"}
        r["catalog"] = "draft"
        v = dict(batch="draft", schema="literature-materials/1", items={}, final=False)
        (directory/"catalog.json").write_text(json.dumps({"data": v, "sha256": digest(v)}))
        with self.assertRaisesRegex(ValueError, "invalid catalog"):
            packet(self.root, [r])

    def test_ranges(self):
        packet(self.root, [{**self.a, "scope": "complete", "ranges": [[1, 4]]}])
        for args in (dict(scope="complete"), dict(ranges=[[1, 2]]), dict(ranges=[[True, 4]]),
                     dict(ranges=[[1, 3], [3, 4]]), dict(ranges=[[2, 5]]), dict(ranges=[])):
            with self.assertRaises(ValueError):
                packet(self.root, [{**self.a, **args}])

    def test_catalog_identity_and_history(self):
        directory = self.root/"raw/literature/archive"
        directory.mkdir(parents=True)
        r = {k: v for k, v in self.a.items() if k != "body"}
        r["catalog"] = "archive"
        entry = {"request": {"id": "R1", "doi": r["doi"], "title": r["title"]}, "state": "obtained",
                 "artifact": {"service": "test", "text_sha256": "a"*64, "lines": 4}}
        v = dict(batch="archive", schema="literature-materials/1", items={"R1": entry})
        path = directory/"catalog.json"
        obj = {"data": v, "sha256": digest(v)}
        path.write_text(json.dumps(obj))
        self.assertEqual(packet(self.root, [r])["data"]["readings"][0]["material"]["batch"], "archive")
        with self.assertRaises(ValueError):
            packet(self.root, [{**r, "doi": "10.1234/different"}])
        entry["artifact"]["lines"] = 99
        path.write_text(json.dumps(obj))
        with self.assertRaises(ValueError):
            packet(self.root, [r])

    def test_collisions_and_privacy(self):
        for group in ([self.a, self.a], [self.a, {**self.a, "id": "R2"}],
                      [{**self.a, "body": "../data.md"}], [{**self.a, "body": str(self.root/"data.md")}],
                      [{**self.a, "source_url": "https://example.org/?token=fake"}]):
            with self.assertRaises(ValueError):
                packet(self.root, group)

    def test_do_not_overwrite(self):
        f = self.root/"input.json"
        f.write_text(json.dumps([self.a]), encoding="utf-8")
        cmd = [sys.executable, "-B", str(SCRIPT), str(self.root), str(f), "--output", "out.json"]
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        out = self.root/"out.json"
        expected = read(out)
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertEqual(read(out), expected)


if __name__ == "__main__":
    unittest.main()
