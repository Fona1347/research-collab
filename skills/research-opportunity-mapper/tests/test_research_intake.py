"""Synthetic, offline regression for the single Mapper entry point."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SKILL / "scripts"), str(SKILL / "tests")]

from fixture_factory import load_manifest, make_run, save_manifest
from init_run import initialize_run, parse_args
from research_intake import LANES, capabilities, digest, inspect_input, quick, survey
from rom_contract import ContractError, DEPTH_REVIEWS, SKILL_ID, runtime_errors
from validate_run import validate

DAY = date(2025, 8, 11)


def scout():
    return {"schema": "mapper-scout/1", "question": "Worth testing?", "as_of": str(DAY),
            "decision": "hold", "reason": "No matched comparator", "scope": "Screening only",
            "assumptions": ["The control can be built"], "unknowns": ["Cost"],
            "next": "Check a matched control", "sources": [], "routes": []}


def sample():
    lanes = {name: "unsearched" for name in LANES}
    lanes["anchor"] = "hit"
    return {"schema": "survey-evidence/1", "topic": "Synthetic review", "as_of": str(DAY),
            "revision": 1, "state": "partial", "limits": ["No full text"],
            "coverage": lanes, "cumulative_coverage": lanes,
            "sources": [{"id": "R1", "url": "https://example.org/a", "year": 2025,
                         "title": "Synthetic test", "status": "published", "access": "abstract"}],
            "claims": [{"id": "C1", "kind": "observation", "wording": "An effect was observed",
                        "text": "Signal", "condition": "Ambient", "limitation": "Single sample",
                        "confidence": "Low"}],
            "evidence": [{"id": "E1", "source": "R1", "claim": "C1", "direct": True,
                          "chain": "series-1", "stance": "limit", "locator": "Abstract",
                          "finding": "Effect in one sample only"}]}


def pack(data):
    return {"data": data, "sha256": digest(data)}


class ResearchIntakeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="mapper intake ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.work = self.root / "work"
        self.work.mkdir()

    def write(self, name, content):
        p = self.work / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(content), encoding="utf-8")
        return p

    def init(self, *extra):
        return initialize_run(parse_args(["--workspace-root", str(self.work), "--domain", "Fixture",
                                          "--output", str(self.work / "runs"), "--date", str(DAY),
                                          *map(str, extra)]))

    def test_quick_without_proposals_is_a_valid_read_only_result(self):
        self.assertEqual("context-only", quick(scout(), DAY)["use"])
        p = self.write("scout.json", {**scout(), "decision": "stop"})
        before = p.read_bytes()
        self.assertTrue(inspect_input("quick", p, DAY)["limits"])
        self.assertEqual(before, p.read_bytes())
        self.assertEqual([p], list(self.work.iterdir()))

    def test_quick_explore_needs_real_links_and_a_kill_test(self):
        brief = {**scout(), "decision": "explore"}
        with self.assertRaises(ContractError):
            quick(brief, DAY)
        brief["sources"] = [{**sample()["sources"][0], "locator": "Summary"}]
        route = {"mechanism": "Relaxation", "alternative": "Noise", "baseline": "Simple filter",
                 "pilot": "Match bandwidth", "kill": "No residual effect", "evidence": ["R1"]}
        brief["routes"] = [route]
        quick(brief, DAY)
        for change in ({"evidence": ["R2"]}, {"kill": ""}, {"evidence": []}):
            with self.subTest(change=change), self.assertRaises(ContractError):
                quick({**brief, "routes": [{**route, **change}]}, DAY)

    def test_legacy_quick_is_context_only_and_never_parent_identity(self):
        f = self.write("legacy/run-manifest.json",
                       {"skill": SKILL_ID + "-quick", "schema_version": "1.2",
                        "run_id": "old", "domain": "Synthetic archive"})
        original = f.read_bytes()
        with self.assertRaises(ContractError):
            self.init("--parent-run", f.parent)
        result = load_manifest(self.init("--legacy-quick", f))
        self.assertEqual("legacy-quick", result["context_sources"][0]["role"])
        self.assertEqual([], result["lineage"]["parents"])
        self.assertEqual(f.read_bytes(), original)

    def test_stale_digest_invalid_json_or_future_evidence_create_nothing(self):
        record = pack(sample())
        record["data"]["topic"] = "Changed"
        f = self.write("survey.json", record)
        with self.assertRaises(ContractError):
            self.init("--survey-evidence", f)
        f.write_text('{"data": 1, "data": 2}', encoding="utf-8")
        with self.assertRaises(ContractError):
            self.init("--survey-evidence", f)
        with self.assertRaises(ContractError):
            survey(pack(sample()), date(2024, 1, 1))
        self.assertFalse((self.work / "runs").exists())

    def test_review_keeps_scope_limit_stance_access_and_identity(self):
        envelope = pack(sample())
        view = survey(envelope, DAY)
        row, = view["queue"]
        self.assertTrue(row["origin"].startswith(envelope["sha256"] + "/C1/E1/R1"))
        self.assertEqual("unverified", row["verification"])
        self.assertIsNone(row["canonical_ref"])
        self.assertEqual("limit", row["evidence"]["stance"])
        self.assertEqual("abstract", row["source"]["access"])
        self.assertEqual(["No full text"], view["limits"])

    def test_rehashed_invalid_handoffs_do_not_pass(self):
        for section, change in (
            ("sources", {"status": "retracted"}), ("sources", {"access": "metadata"}),
            ("sources", {"url": "file:///private"}), ("sources", {"year": 2099}),
            ("sources", {"url": "https://doi.org/10.1234/a", "doi": "10.1234/b"}),
            ("evidence", {"claim": "C404"}), ("evidence", {"source": "R73"}),
            ("evidence", {"locator": ""}), ("evidence", {"direct": "yes"}),
            ("claims", {"confidence": "verified"}), ("claims", {"wording": ""}),
        ):
            data = sample()
            data[section][0].update(change)
            with self.subTest(change=change), self.assertRaises(ContractError):
                survey(pack(data), DAY)
        for section in ("claims", "sources", "evidence"):
            data = sample()
            data[section].append(data[section][0])
            with self.assertRaises(ContractError):
                survey(pack(data), DAY)

    def test_context_links_do_not_promote_evidence_or_mutate_sources(self):
        brief = self.write("quick.json", scout())
        f = self.write("survey.json", pack(sample()))
        run = self.init("--quick-brief", brief, "--survey-evidence", f,
                        "--depth", "deep", "--mode", "focus", "--lens", "frontier-led")
        obj = load_manifest(run)
        self.assertEqual(("deep", "focus", "frontier-led"),
                         (obj["research_depth"], obj["task_mode"], obj["discovery_lens"]))
        self.assertEqual(set(DEPTH_REVIEWS), set(obj["depth_review"]))
        self.assertFalse(any(obj["inherited_ids"].values()))
        self.assertEqual(["quick-brief", "survey-evidence"], [c["role"] for c in obj["context_sources"]])
        self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(), obj["context_sources"][1]["snapshot_sha256"])
        self.assertNotIn("example.org/a", (run / "03_evidence-matrix.md").read_text(encoding="utf8"))

    def version(self, rank):
        folder = self.work / "group" / f"v{rank}"
        folder.mkdir(parents=True)
        f = folder / ("capability-table.md" if rank == 1 else "capability-addendum.md")
        f.write_bytes(b"Test only")
        self.write(folder / "profile-manifest.json", {
            "profile_manifest_version": 1, "profile_id": "group-device-capabilities",
            "version": folder.name, "created_on": str(DAY),
            "classification": "optional_non_evidentiary_capability_profile",
            "status": "ready_for_read_only_reference_with_declared_gaps",
            "files": [{"path": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()},
                      {"path": "sources/never-open.json", "sha256": "ignored"}]})
        return f

    def test_cumulative_versions_include_only_manifests_and_declared_summaries(self):
        a, b = self.version(1), self.version(2)
        obj = load_manifest(self.init("--capability-root", b.parent))
        self.assertEqual("standard", obj["research_depth"])
        self.assertEqual(4, len(obj["context_sources"]))
        a.write_bytes(b"Drift")
        with self.assertRaisesRegex(ContractError, "v1/capability-table.md"):
            capabilities(self.work, b.parent, DAY)

    def test_profile_escape_and_out_of_scope_input(self):
        f = self.version(1)
        p = f.parent / "profile-manifest.json"
        data = json.loads(p.read_text(encoding="utf8"))
        data["files"].append({"path": "../other.md"})
        self.write(p, data)
        with self.assertRaises(ContractError):
            self.init("--capability-root", f.parent)
        outside = self.root / "other.json"
        outside.write_text(json.dumps(scout()), encoding="utf8")
        with self.assertRaises(ContractError):
            self.init("--quick-brief", outside)
        self.assertFalse((self.work / "runs").exists())

    def test_formal_old_pair_is_readable_mixed_and_fake_depth_are_rejected(self):
        run = make_run(self.work)
        manifest = load_manifest(run)
        del manifest["research_depth"]
        manifest.update(skill_version="2.2.0", validator_version="2.2.0")
        save_manifest(run, manifest)
        self.assertEqual([], validate(run, workspace_root=self.work).errors)
        self.assertTrue(runtime_errors({**manifest, "validator_version": "2.3.0"}))
        self.assertTrue(runtime_errors({**manifest, "research_depth": "quick"}))

    def test_complete_deep_needs_review_and_all_standard_gates(self):
        run = make_run(self.work)
        manifest = load_manifest(run)
        manifest.update(research_depth="deep", depth_review=dict.fromkeys(DEPTH_REVIEWS))
        save_manifest(run, manifest)
        self.assertTrue(any("depth_review" in m for m in validate(run, workspace_root=self.work).errors))
        manifest["depth_review"] = dict(zip(DEPTH_REVIEWS, [
            "Fig. 1 conditions verified", "Matched comparator search returned one adverse finding",
            "Removing study A reverses the ranking", "Self-check repeated under shorter budget"]))
        save_manifest(run, manifest)
        self.assertEqual([], validate(run, workspace_root=self.work).errors)
        (run / "03_evidence-matrix.md").write_bytes(b"Missing content")
        self.assertTrue(validate(run, workspace_root=self.work).errors)


if __name__ == "__main__":
    unittest.main()
