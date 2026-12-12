"""Collect release, artifact, dependency, and verification evidence."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _run_git(repo: Path, args: list[str]) -> str:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return res.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_git_info(repo: Path, since_ref: str | None) -> dict[str, Any]:
    commit = _run_git(repo, ["rev-parse", "HEAD"])
    short_commit = _run_git(repo, ["rev-parse", "--short", "HEAD"])
    branch = _run_git(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
    tag = _run_git(repo, ["describe", "--tags", "--exact-match"])
    author = _run_git(repo, ["log", "-1", "--format=%an <%ae>"])
    commit_date = _run_git(repo, ["log", "-1", "--format=%cI"])

    base = since_ref or _run_git(repo, ["describe", "--tags", "--abbrev=0", "HEAD~1"])
    changes: list[str] = []
    if base:
        raw = _run_git(repo, ["log", f"{base}..HEAD", "--oneline", "--no-decorate"])
        changes = [line for line in raw.splitlines() if line.strip()]

    return {
        "commit": commit or "unknown",
        "short_commit": short_commit or "unknown",
        "branch": branch or "unknown",
        "tag": tag or None,
        "author": author or "unknown",
        "commit_date": commit_date or None,
        "since_ref": base or None,
        "changes": changes,
    }


def _collect_artifacts(repo: Path, patterns: list[str]) -> list[dict[str, Any]]:
    seen: set[Path] = set()
    artifacts: list[dict[str, Any]] = []
    for pattern in patterns:
        for match in sorted(repo.glob(pattern)):
            if match.is_file() and match not in seen:
                seen.add(match)
                rel = match.relative_to(repo).as_posix()
                artifacts.append(
                    {
                        "path": rel,
                        "bytes": match.stat().st_size,
                        "sha256": _sha256_file(match),
                    }
                )
    return artifacts


def _load_optional_json(path: Path | None) -> Any:
    if path is None or not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


FRAMEWORK_CONTROLS: dict[str, list[str]] = {
    "general": [
        "Git commit and change range recorded",
        "Tracked dependency and config hashes recorded",
        "Automated check reports attached",
        "Release sign-off recorded",
    ],
    "eu-ai-act": [
        "Annex IV technical documentation: commit, prompts, and config hashes",
        "Risk management & accuracy check (figcheck / evals attached)",
        "Third-party component & CVE review (pkgqual attached)",
        "Human oversight sign-off recorded",
    ],
    "gxp": [
        "21 CFR Part 11 / Annex 11 change control: commit and diff range",
        "Dependency qualification record (pkgqual) attached",
        "Automated verification / grounding evidence attached",
        "QA / System Owner sign-off recorded",
    ],
}


def _diff_artifacts(current: list[dict[str, Any]], previous_path: Path | None) -> dict[str, list[str]] | None:
    if previous_path is None or not previous_path.is_file():
        return None
    old_data = json.loads(previous_path.read_text(encoding="utf-8"))
    old_map = {a["path"]: a["sha256"] for a in old_data.get("artifacts", [])}
    cur_map = {a["path"]: a["sha256"] for a in current}
    return {
        "added": [p for p in cur_map if p not in old_map],
        "modified": [p for p in cur_map if p in old_map and cur_map[p] != old_map[p]],
        "removed": [p for p in old_map if p not in cur_map],
    }


def build_pack(
    repo: Path,
    *,
    release_name: str | None = None,
    since_ref: str | None = None,
    artifact_globs: list[str] | None = None,
    figcheck_report: Path | None = None,
    pkgqual_report: Path | None = None,
    sbom_path: Path | None = None,
    approver: str | None = None,
    framework: str = "general",
    previous_pack: Path | None = None,
    model_id: str | None = None,
    owner: str | None = None,
    intended_use: str | None = None,
) -> dict[str, Any]:
    """Build a canonical release evidence pack dictionary."""
    repo = repo.resolve()
    git_info = _collect_git_info(repo, since_ref)
    globs = artifact_globs or [
        "pyproject.toml",
        "requirements*.txt",
        "prompts/**/*",
        "prompts/*",
        "configs/**/*",
        "configs/*",
    ]
    artifacts = _collect_artifacts(repo, globs)

    fig_data = _load_optional_json(figcheck_report)
    pkg_data = _load_optional_json(pkgqual_report)

    checks: dict[str, Any] = {}
    if fig_data is not None:
        findings = fig_data.get("findings", []) if isinstance(fig_data, dict) else []
        checks["figcheck"] = {
            "ok": bool(fig_data.get("ok", len(findings) == 0)) if isinstance(fig_data, dict) else False,
            "finding_count": len(findings),
            "findings": findings[:25],
        }
    if pkg_data is not None:
        checks["pkgqual"] = pkg_data
    sbom_data = _load_optional_json(sbom_path)
    if isinstance(sbom_data, dict):
        checks["sbom"] = {
            "format": sbom_data.get("bomFormat", "CycloneDX"),
            "spec_version": sbom_data.get("specVersion"),
            "component_count": len(sbom_data.get("components", [])),
            "sha256": _sha256_file(sbom_path),
        }

    pack: dict[str, Any] = {
        "schema_version": "0.1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "release": release_name or git_info["tag"] or git_info["short_commit"],
        "repository": repo.name,
        "git": git_info,
        "artifacts": artifacts,
        "checks": checks,
        "framework": framework,
        "controls": FRAMEWORK_CONTROLS.get(framework, FRAMEWORK_CONTROLS["general"]),
        "system": {
            "model_id": model_id,
            "owner": owner,
            "intended_use": intended_use,
        },
        "artifact_diff": _diff_artifacts(artifacts, previous_pack),
        "signoff": {
            "approver": approver or "Pending QA / Risk sign-off",
            "status": "approved" if approver else "pending",
        },
    }

    canonical = json.dumps(pack, sort_keys=True, separators=(",", ":")).encode("utf-8")
    pack["pack_sha256"] = hashlib.sha256(canonical).hexdigest()
    return pack
