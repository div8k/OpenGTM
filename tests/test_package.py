import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from open_gtm.package import PackageError, build_package, unsafe_member, verify_zip
from open_gtm.skillcheck import parse_frontmatter, validate_repo, validate_skill

from .helpers import REPO


def copy_repo() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="opengtm-pkg-"))
    shutil.copytree(REPO / "skills", tmp / "skills")
    return tmp


class PackageTests(unittest.TestCase):
    def test_skill_validates(self):
        errors, _ = validate_skill(REPO / "skills" / "open-gtm")
        self.assertEqual(errors, [])

    def test_repo_validates(self):
        errors, _, summary = validate_repo(REPO)
        self.assertEqual(errors, [])
        self.assertEqual(summary["seed_sources"], 46)

    def test_package_builds_and_is_valid(self):
        tmp = copy_repo()
        try:
            info = build_package(tmp, out_dir=tmp / "dist")
            with zipfile.ZipFile(info["path"]) as zf:
                names = zf.namelist()
            self.assertIn("open-gtm/SKILL.md", names)
            self.assertTrue(all(n.startswith("open-gtm/") for n in names))
            self.assertTrue(any(n.startswith("open-gtm/references/") for n in names))
            again = build_package(tmp, out_dir=tmp / "dist2")
            self.assertEqual(info["sha256"], again["sha256"], "builds are reproducible")
        finally:
            shutil.rmtree(tmp)

    def test_package_fails_with_business_state(self):
        tmp = copy_repo()
        try:
            leak = tmp / "skills" / "open-gtm" / "examples" / "real-client.json"
            leak.write_text(json.dumps({"private_state": True, "id": "real-client"}))
            with self.assertRaises(PackageError) as ctx:
                build_package(tmp, out_dir=tmp / "dist")
            self.assertIn("private_state", str(ctx.exception))
            leak.unlink()
            (tmp / "skills" / "open-gtm" / ".env").write_text("ANTHROPIC_API_KEY=x\n")
            with self.assertRaises(PackageError):
                build_package(tmp, out_dir=tmp / "dist")
        finally:
            shutil.rmtree(tmp)

    def test_zip_traversal_detected(self):
        for bad in ("../evil.md", "/abs.md", "open-gtm/../../x", "other/SKILL.md", "C:/x", "open-gtm\\x"):
            self.assertTrue(unsafe_member(bad), bad)
        self.assertEqual(unsafe_member("open-gtm/references/hooks.md"), "")
        tmp = Path(tempfile.mkdtemp())
        try:
            z = tmp / "bad.zip"
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("open-gtm/SKILL.md", "x")
                zf.writestr("open-gtm/../../escape.txt", "x")
            with self.assertRaises(PackageError):
                verify_zip(z)
        finally:
            shutil.rmtree(tmp)

    def test_frontmatter_limits(self):
        tmp = copy_repo()
        try:
            skill = tmp / "skills" / "open-gtm" / "SKILL.md"
            text = skill.read_text()
            fields, _, _ = parse_frontmatter(text)
            self.assertLessEqual(len(fields["description"]), 200)
            skill.write_text(text.replace("name: open-gtm", "name: Open GTM", 1))
            errors, _ = validate_skill(skill.parent)
            self.assertTrue(any("name" in e for e in errors))
            skill.write_text(text.replace("license: MIT", "license: MIT\nargument-hint: x", 1))
            errors, _ = validate_skill(skill.parent)
            self.assertTrue(any("not accepted" in e for e in errors))
        finally:
            shutil.rmtree(tmp)

    def test_broken_reference_detected(self):
        tmp = copy_repo()
        try:
            (tmp / "skills" / "open-gtm" / "references" / "hooks.md").unlink()
            errors, _ = validate_skill(tmp / "skills" / "open-gtm")
            self.assertTrue(any("hooks.md" in e for e in errors))
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
