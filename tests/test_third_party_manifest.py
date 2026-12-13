import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "3rd_party" / "MANIFEST.toml"
PYPROJECT = ROOT / "pyproject.toml"
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
KINDS = {"pypi", "reference", "external"}
STATUSES = {"active", "reference-only", "unavailable", "rejected"}
REQUIRED = {
    "name",
    "slug",
    "kind",
    "status",
    "purpose",
    "upstream_url",
    "upstream_version",
    "upstream_revision",
    "license_spdx",
    "modifications",
    "redistribute",
}


class ThirdPartyManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with MANIFEST.open("rb") as handle:
            cls.data = tomllib.load(handle)
        cls.entries = cls.data["third_party"]
        cls.pyproject_text = PYPROJECT.read_text(encoding="utf-8")

    def test_schema_version(self):
        self.assertEqual(self.data["schema_version"], 1)
        self.assertTrue(self.data["policy"])

    def test_entries_are_unique_and_well_formed(self):
        slugs = [entry["slug"] for entry in self.entries]
        self.assertEqual(len(slugs), len(set(slugs)))
        for entry in self.entries:
            self.assertRegex(entry["slug"], SLUG_RE)
            self.assertIn(entry["kind"], KINDS)
            self.assertIn(entry["status"], STATUSES)
            missing = REQUIRED - set(entry)
            self.assertFalse(missing, f"{entry['slug']} missing {sorted(missing)}")

    def test_licence_files_exist(self):
        for entry in self.entries:
            licence = entry.get("license_file", "")
            if licence:
                path = ROOT / licence
                self.assertTrue(path.is_file(), f"{entry['slug']} missing {licence}")
                self.assertTrue(path.stat().st_size > 0)

    def test_unlicensed_entries_are_documented_only(self):
        for entry in self.entries:
            if entry["license_spdx"] in {"NOASSERTION", "NONE"}:
                self.assertEqual(entry["redistribute"], False)
                self.assertEqual(entry["kind"], "external")
                self.assertEqual(entry.get("license_file"), "")

    def test_pypi_entries_are_declared(self):
        declared = self.pyproject_text.lower().replace("_", "-")
        for entry in self.entries:
            if entry["kind"] != "pypi":
                continue
            package = entry["name"].lower().replace("_", "-")
            self.assertIn(package, declared, f"{package} not declared in pyproject.toml")

    def test_reference_entries_pin_full_commits(self):
        for entry in self.entries:
            if entry["kind"] != "reference":
                continue
            self.assertRegex(entry["upstream_revision"], SHA_RE)
            self.assertTrue(entry["upstream_url"].startswith("https://"))
            self.assertEqual(entry["redistribute"], False)

    def test_external_entries_are_never_fetched(self):
        for entry in self.entries:
            if entry["kind"] != "external":
                continue
            self.assertEqual(entry["redistribute"], False)


if __name__ == "__main__":
    unittest.main()
