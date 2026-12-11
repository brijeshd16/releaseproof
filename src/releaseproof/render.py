"""Render release evidence packs to Markdown and self-contained HTML."""

from __future__ import annotations

import html
from typing import Any


def render_markdown(pack: dict[str, Any]) -> str:
    git = pack["git"]
    lines = [
        f"# Release Evidence Pack: {pack['release']}",
        "",
        f"- **Repository:** `{pack['repository']}`",
        f"- **Generated at:** `{pack['generated_at']}`",
        f"- **Commit:** `{git['commit']}` (`{git['branch']}`)",
        f"- **Author:** {git['author']}",
        f"- **Sign-off:** {pack['signoff']['approver']} ({pack['signoff']['status']})",
        f"- **Pack SHA-256:** `{pack['pack_sha256']}`",
        "",
    ]

    if git["changes"]:
        lines.append(f"## Changes since `{git['since_ref']}`")
        lines.append("")
        for c in git["changes"]:
            lines.append(f"- `{c}`")
        lines.append("")

    lines.append("## Tracked Artifacts")
    lines.append("")
    if pack["artifacts"]:
        lines.append("| Path | Bytes | SHA-256 |")
        lines.append("| --- | ---: | --- |")
        for a in pack["artifacts"]:
            lines.append(f"| `{a['path']}` | {a['bytes']} | `{a['sha256'][:16]}...` |")
    else:
        lines.append("No matching artifacts found.")
    lines.append("")

    lines.append("## Automated Checks")
    lines.append("")
    checks = pack["checks"]
    if not checks:
        lines.append("No external check reports attached.")
    else:
        if "figcheck" in checks:
            fc = checks["figcheck"]
            status = "PASS" if fc["ok"] else f"FAIL ({fc['finding_count']} finding(s))"
            lines.append(f"- **figcheck:** {status}")
        if "pkgqual" in checks:
            lines.append("- **pkgqual:** Attached")
    lines.append("")
    lines.append(f"## Compliance Controls ({pack.get('framework', 'general')})")
    lines.append("")
    for ctrl in pack.get("controls", []):
        lines.append(f"- [x] {ctrl}")
    lines.append("")
    return "\n".join(lines)


def render_pr_comment(pack: dict[str, Any]) -> str:
    """Render a compact summary suitable for a GitHub PR comment."""
    checks = pack["checks"]
    fc_status = "not attached"
    if "figcheck" in checks:
        fc = checks["figcheck"]
        fc_status = "PASS" if fc["ok"] else f"FAIL ({fc['finding_count']} findings)"
    pkg_status = "attached" if "pkgqual" in checks else "not attached"
    sign_url = pack["signoff"].get("sign_url")
    sign_line = f"- **Sign-off:** [{pack['signoff']['approver']} ({pack['signoff']['status']})]({sign_url})\n" if sign_url else f"- **Sign-off:** {pack['signoff']['approver']} ({pack['signoff']['status']})\n"
    return (
        f"### Release Evidence Pack: `{pack['release']}`\n\n"
        f"- **Framework:** `{pack.get('framework', 'general')}`\n"
        f"- **Tracked artifacts:** {len(pack['artifacts'])}\n"
        f"- **figcheck:** {fc_status}\n"
        f"- **pkgqual:** {pkg_status}\n"
        f"{sign_line}"
        f"- **Pack SHA-256:** `{pack['pack_sha256'][:16]}...`\n"
    )


def render_html(pack: dict[str, Any]) -> str:
    esc = html.escape
    git = pack["git"]

    changes_html = "".join(f"<li><code>{esc(c)}</code></li>" for c in git["changes"]) or "<li>No range diff available.</li>"
    artifacts_rows = "".join(
        f"<tr><td><code>{esc(a['path'])}</code></td><td>{a['bytes']}</td><td><code>{esc(a['sha256'])}</code></td></tr>"
        for a in pack["artifacts"]
    ) or "<tr><td colspan='3'>No matching artifacts found.</td></tr>"

    checks = pack["checks"]
    check_items: list[str] = []
    if "figcheck" in checks:
        fc = checks["figcheck"]
        badge = "PASS" if fc["ok"] else f"FAIL ({fc['finding_count']} findings)"
        check_items.append(f"<li><b>figcheck:</b> {esc(badge)}</li>")
    if "pkgqual" in checks:
        check_items.append("<li><b>pkgqual:</b> Qualification report attached</li>")
    if not check_items:
        check_items.append("<li>No external check reports attached.</li>")

    controls_html = "".join(f"<li>&#9745; {esc(c)}</li>" for c in pack.get("controls", []))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Release Evidence Pack: {esc(str(pack['release']))}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 900px; margin: 40px auto; padding: 0 20px; color: #1c1c1e; line-height: 1.5; }}
  h1, h2 {{ border-bottom: 1px solid #ddd; padding-bottom: 6px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 14px; }}
  th, td {{ text-align: left; padding: 8px; border-bottom: 1px solid #eee; }}
  code {{ background: #f4f4f6; padding: 2px 5px; border-radius: 4px; font-size: 13px; }}
  .meta {{ background: #f8f8fa; padding: 14px 18px; border-radius: 8px; border: 1px solid #e5e5ea; }}
</style>
</head>
<body>
<h1>Release Evidence Pack: {esc(str(pack['release']))}</h1>
<div class="meta">
  <p><b>Repository:</b> <code>{esc(pack['repository'])}</code></p>
  <p><b>Generated:</b> <code>{esc(pack['generated_at'])}</code></p>
  <p><b>Commit:</b> <code>{esc(git['commit'])}</code> ({esc(git['branch'])})</p>
  <p><b>Sign-off:</b> {esc(pack['signoff']['approver'])} ({esc(pack['signoff']['status'])})</p>
  <p><b>Pack SHA-256:</b> <code>{esc(pack['pack_sha256'])}</code></p>
</div>
<h2>Changes</h2>
<ul>{changes_html}</ul>
<h2>Tracked Artifacts</h2>
<table>
  <thead><tr><th>Path</th><th>Bytes</th><th>SHA-256</th></tr></thead>
  <tbody>{artifacts_rows}</tbody>
</table>
<h2>Automated Checks</h2>
<ul>{"".join(check_items)}</ul>
<h2>Compliance Controls ({esc(str(pack.get("framework", "general")))})</h2>
<ul>{controls_html}</ul>
</body>
</html>
"""
