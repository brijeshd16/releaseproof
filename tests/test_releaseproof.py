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

            prev = root / "prev.json"
            prev.write_text(json.dumps({"artifacts": [{"path": "pyproject.toml", "sha256": "0" * 64}]}), encoding="utf-8")
            pack2 = build_pack(root, release_name="v1.0.1", previous_pack=prev, model_id="claude-sonnet", owner="ml-team")
            self.assertEqual(pack2["artifact_diff"]["modified"], ["pyproject.toml"])
            self.assertEqual(pack2["system"]["model_id"], "claude-sonnet")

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

    def test_cli_upload_url_attaches_sign_url(self):
        import io
        from unittest.mock import patch

        class FakeResp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
            out = root / "out"
            with patch("urllib.request.urlopen", return_value=FakeResp(b'{"sign_url":"https://cloud.example/sign/abc"}')):
                rc = main([
                    "collect",
                    "--repo",
                    str(root),
                    "--release",
                    "v0.3.0",
                    "--upload-url",
                    "https://cloud.example",
                    "--api-key",
                    "tok",
                    "--pr-comment",
                    "--out",
                    str(out),
                ])
            self.assertEqual(rc, 0)
            self.assertIn("https://cloud.example/sign/abc", (out / "pr-comment.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
