"""Command-line interface for releaseproof."""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
from pathlib import Path

from releaseproof.collector import FRAMEWORK_CONTROLS, build_pack
from releaseproof.render import render_html, render_markdown, render_pr_comment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="releaseproof",
        description="Generate signable compliance and audit evidence packs for AI and data releases.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("collect", help="Collect release evidence into JSON, Markdown, and HTML files.")
    collect.add_argument("--repo", type=Path, default=Path("."), help="Path to git repository (default: .)")
    collect.add_argument("--release", help="Release name or version (defaults to git tag or short SHA)")
    collect.add_argument("--since", help="Base git ref for commit changelog")
    collect.add_argument("--artifact", action="append", dest="artifacts", help="Glob pattern for artifacts to hash (repeatable)")
    collect.add_argument("--figcheck", type=Path, help="Optional path to figcheck --json output")
    collect.add_argument("--pkgqual", type=Path, help="Optional path to pkgqual JSON output")
    collect.add_argument("--sbom", type=Path, help="Optional path to CycloneDX SBOM JSON (.cdx.json)")
    collect.add_argument("--approver", help="Approver name/email if pre-approved")
    collect.add_argument("--framework", choices=list(FRAMEWORK_CONTROLS), default="general", help="Compliance control template")
    collect.add_argument("--previous", type=Path, help="Previous evidence.json to diff artifact changes against")
    collect.add_argument("--model-id", help="Model identifier for Annex IV / system metadata")
    collect.add_argument("--owner", help="System owner name or team")
    collect.add_argument("--intended-use", help="Short intended-use statement")
    collect.add_argument("--pr-comment", action="store_true", help="Also write pr-comment.md for GitHub PR gates")
    collect.add_argument("--upload-url", help="Optional releaseproof-cloud base URL to upload the pack for QA sign-off")
    collect.add_argument("--api-key", help="Bearer token for --upload-url (defaults to RELEASEPROOF_API_KEY env var)")
    collect.add_argument("--out", type=Path, default=Path("release-pack"), help="Output directory (default: release-pack)")

    args = parser.parse_args(argv)
    if args.command == "collect":
        pack = build_pack(
            args.repo,
            release_name=args.release,
            since_ref=args.since,
            artifact_globs=args.artifacts,
            figcheck_report=args.figcheck,
            pkgqual_report=args.pkgqual,
            sbom_path=args.sbom,
            approver=args.approver,
            framework=args.framework,
            previous_pack=args.previous,
            model_id=args.model_id,
            owner=args.owner,
            intended_use=args.intended_use,
        )
        out: Path = args.out
        out.mkdir(parents=True, exist_ok=True)
        if args.upload_url:
            token = args.api_key or os.environ.get("RELEASEPROOF_API_KEY", "")
            req = urllib.request.Request(
                f"{args.upload_url.rstrip('/')}/api/packs",
                data=json.dumps(pack).encode("utf-8"),
                headers={
                    "content-type": "application/json",
                    **({"authorization": f"Bearer {token}"} if token else {}),
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                uploaded = json.loads(resp.read().decode("utf-8"))
            if "sign_url" in uploaded:
                pack["signoff"]["sign_url"] = uploaded["sign_url"]
                print(f"Sign-off URL: {uploaded['sign_url']}")
        (out / "evidence.json").write_text(json.dumps(pack, indent=2), encoding="utf-8")
        (out / "evidence.md").write_text(render_markdown(pack), encoding="utf-8")
        (out / "evidence.html").write_text(render_html(pack), encoding="utf-8")
        if args.pr_comment:
            (out / "pr-comment.md").write_text(render_pr_comment(pack), encoding="utf-8")
        print(f"Wrote release evidence pack to {out} (sha256={pack['pack_sha256'][:12]})")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
