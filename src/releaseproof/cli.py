"""Command-line interface for releaseproof."""

from __future__ import annotations

import argparse
import json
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
    collect.add_argument("--approver", help="Approver name/email if pre-approved")
    collect.add_argument("--framework", choices=list(FRAMEWORK_CONTROLS), default="general", help="Compliance control template")
    collect.add_argument("--pr-comment", action="store_true", help="Also write pr-comment.md for GitHub PR gates")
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
            approver=args.approver,
            framework=args.framework,
        )
        out: Path = args.out
        out.mkdir(parents=True, exist_ok=True)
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
