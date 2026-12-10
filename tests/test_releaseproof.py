import json
import tempfile
import unittest
from pathlib import Path

from releaseproof.cli import main
from releaseproof.collector import build_pack
from releaseproof.render import render_html, render_markdown


class TestReleaseProof(unittest.TestCase):
    def test_build_and_render_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
            fc = root / "figcheck.json"
            fc.write_text(json.dumps({"ok": True, "findings": []}), encoding="utf-8")

            pack = build_pack(root, release_name="v1.0.0", figcheck_report=fc, approver="qa@example.com")
            self.assertEqual(pack["release"], "v1.0.0")
            self.assertEqual(pack["signoff"]["status"], "approved")
            self.assertEqual(len(pack["artifacts"]), 1)
            self.assertTrue(pack["checks"]["figcheck"]["ok"])
            self.assertEqual(len(pack["pack_sha256"]), 64)

            md = render_markdown(pack)
            self.assertIn("Release Evidence Pack: v1.0.0", md)
            self.assertIn("figcheck:** PASS", md)

            html_doc = render_html(pack)
            self.assertIn("<h1>Release Evidence Pack: v1.0.0</h1>", html_doc)

    def test_cli_writes_all_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("fastapi==0.115.0\n", encoding="utf-8")
            out = root / "out"
            rc = main(["collect", "--repo", str(root), "--release", "v0.2.0", "--framework", "eu-ai-act", "--pr-comment", "--out", str(out)])
            self.assertEqual(rc, 0)
            self.assertTrue((out / "evidence.json").is_file())
            self.assertTrue((out / "evidence.md").is_file())
            self.assertTrue((out / "evidence.html").is_file())
            self.assertTrue((out / "pr-comment.md").is_file())
            self.assertIn("eu-ai-act", (out / "pr-comment.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
