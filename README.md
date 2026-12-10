# releaseproof

Generate signable compliance and audit evidence packs for AI and data releases.

**[See an example EU AI Act evidence pack](docs/example/evidence.html)** (`evidence.json`, `evidence.md`, `evidence.html`, `pr-comment.md`).

Zero dependencies. Runs in CI/CD (CLI or GitHub Action) and bundles:
- Git commit, tag, author, and changelog range
- SHA-256 hashes of tracked prompts, configs, and dependency manifests
- Grounding and package-qualification results from [`figcheck`](https://github.com/brijeshd16/figcheck) and [`pkgqual`](https://github.com/brijeshd16/pkgqual)
- Sign-off metadata and a canonical `pack_sha256` digest

Outputs `evidence.json`, `evidence.md`, and a self-contained `evidence.html` ready for QA, Risk, or EU AI Act / GxP review.

## Install

```bash
pip install -e .
```

Python 3.10 or newer.

## Quickstart

```bash
releaseproof collect --release v1.0.0 --out release-pack
```

With `figcheck` and `pkgqual` reports attached:

```bash
releaseproof collect \
  --release v1.0.0 \
  --figcheck figcheck-report.json \
  --pkgqual pkgqual-report.json \
  --approver "qa@company.com" \
  --out release-pack
```

## GitHub Action

```yaml
- uses: brijeshd16/releaseproof@main
  with:
    release: ${{ github.ref_name }}
    figcheck-report: figcheck-report.json
    out: release-pack
```

## License

MIT
