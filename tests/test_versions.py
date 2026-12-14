"""Exercise version drift and compatibility of the collection ZIP format."""
import json
from pathlib import Path
import tempfile
import unittest

from scripts import skills, versions


class VersionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.name = "sci-plot"
        self.skill = self.root / "skills" / self.name
        for path in ("src/sci_plot", "agents"):
            (self.skill / path).mkdir(parents=True)
        (self.root / "docs/releases").mkdir(parents=True)
        for path in ("README.md", "README.zh-CN.md"):
            (self.root / path).write_text("[v3.0.0](https://github.com/Fona1347/research-collab/releases/tag/v3.0.0)")
        (self.root / "CHANGELOG.md").write_text("## Unreleased\n\n## v3.0.0 - 2026-01-01\n")
        (self.root / "docs/releases/v3.0.0.md").write_text("# Research Collab v3.0.0\n")
        self.doc = self.root / "docs/compatibility.md"
        self.doc.write_text("| sci-plot | old | schema 1 |\n")
        files = {"pyproject.toml": '[project]\nversion = "1.2.3"\n',
                 "src/sci_plot/__init__.py": '__version__ = "1.2.3"\n',
                 "CHANGELOG.md": "## [1.2.3] - 2026-01-01\n",
                 "SKILL.md": "---\nname: sci-plot\ndescription: Synthetic.\n---\n",
                 "agents/openai.yaml": "interface: {}\n", "LICENSE": "Test fixture"}
        for file, value in files.items():
            (self.skill / file).write_text(value)
        (self.skill / "distribution.json").write_text(json.dumps({"format": 1, "files": list(files)}))
        self.index = self.root / "versions.json"
        versions.check(self.root, write=True)

    def test_regeneration_is_stable_and_schema_is_preserved(self):
        before = self.index.read_bytes()
        versions.check(self.root, write=True)
        self.assertEqual(before, self.index.read_bytes())
        self.assertIn("| schema 1 |", self.doc.read_text())
        self.assertEqual(versions.check(self.root)["skills"][self.name]["version"], "1.2.3")

    def test_detect_index_or_document_drift(self):
        for path in (self.index, self.doc):
            with self.subTest(path=path):
                path.write_text(path.read_text().replace("1.2.3", "1.2.4"))
                with self.assertRaisesRegex(ValueError, "Stale"):
                    versions.check(self.root)
                versions.check(self.root, write=True)

    def test_reject_conflicting_runtime_and_changelog(self):
        for file in ("src/sci_plot/__init__.py", "CHANGELOG.md"):
            path = self.skill / file
            before = path.read_text()
            path.write_text(before.replace("1.2.3", "1.2.4"))
            with self.assertRaisesRegex(ValueError, self.name):
                versions.check(self.root, write=True)
            path.write_text(before)

    def test_missing_or_duplicate_document_rows(self):
        for text in ("", self.doc.read_text() * 2):
            with self.assertRaises(ValueError):
                versions.compatibility(text, versions.build(self.root)["skills"])

    def test_bundle_versions_and_stale_tree(self):
        out = self.root / "bundle.zip"
        skills.package([self.name], out, self.root)
        manifest = skills.check_archive(out)
        self.assertEqual(manifest["collection_version"], "3.0.0")
        self.assertEqual(manifest["skills"][self.name]["version"], "1.2.3")
        (self.skill / "LICENSE").write_text("Changed")
        with self.assertRaisesRegex(skills.GuardError, "stale"):
            skills.package([self.name], out, self.root, dry_run=True)

    def test_version_format(self):
        self.assertEqual(versions.version("0.3.0-beta"), "0.3.0-beta")
        for invalid in ("01.2.3", "v1.2.3", "1.2", "1.2.3-01", "1.2.3-"):
            with self.assertRaises(ValueError):
                versions.version(invalid)
