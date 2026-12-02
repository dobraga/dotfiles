# Security Setup

Security tooling for Python projects: pre-commit hooks, CI auditing, and dependency scanning.

## Tool Installation

Install these tools before running the quick setup commands below.

### Security tools

Pre-commit hooks auto-install tools when run via prek. For manual CLI usage:

```bash
uv tool install zizmor
```

The secret scanner (betterleaks) is built by prek from its hook repo; no manual install.


## Quick Setup

```bash
# 1. Install security hooks
prek install

# 2. Audit existing workflows
zizmor .github/workflows/
```

See [templates/pre-commit-config.yaml](../templates/pre-commit-config.yaml) for a complete hook configuration.

## Tool Matrix

| Tool | Runs | Catches |
|------|------|---------|
| **betterleaks** | pre-commit (staged diff), CI (PR diff) | Leaked API keys, passwords, tokens |
| **zizmor** | pre-commit, CI | Workflow security issues, excessive permissions |
| **pip-audit** | CI, manual | Known CVEs in dependencies |

## Pre-commit Hooks

These run locally before each commit via prek.

### betterleaks - Secret Detection

Prevents committing API keys, passwords and tokens. No baseline file: a false positive is marked on its line.

```yaml
- repo: https://github.com/betterleaks/betterleaks
  rev: v2.0.0-rc.16  # https://github.com/betterleaks/betterleaks/releases
  hooks:
    - id: betterleaks
```

The hook runs `git diff --cached | betterleaks stdin --git-diff`, so it sees only staged changes:
`prek run --all-files` and an empty stage scan nothing. Guard CI with `templates/scan_secrets.sh`, which scans
the diff of the pull request (binary pinned by version and SHA-256; update both together).

**Test it once:** stage a file with a fake key (`aws_key = "AKIAIOSFODNN7ABCDEFG"`), run `git commit`, and
confirm the commit is blocked. The git hook exists only after `prek install`.

**When the hook fails:** if it is a false positive, add `# betterleaks:allow` on that line (or the language's
comment form). If it is a real secret, remove it from the code and rotate the credential.

## CI Security

These run in GitHub Actions on every push/PR.

### zizmor - Workflow Security Audit

Finds security issues in GitHub Actions workflows: excessive permissions, injection risks, untrusted inputs.

```yaml
- repo: https://github.com/zizmorcore/zizmor-pre-commit
  rev: <latest>  # https://github.com/zizmorcore/zizmor-pre-commit/releases
  hooks:
    - id: zizmor
      args: [--persona=regular, --min-severity=medium, --min-confidence=medium]
```

Run manually:

```bash
zizmor .github/workflows/
```

**Fixing `excessive-permissions`:**

By default, workflows get `write` access to everything. Lock down with explicit permissions:

```yaml
# Read-only workflows (lint, test, audit)
permissions:
  contents: read

# Workflows that push or create releases
permissions:
  contents: write

# Workflows that comment on PRs
permissions:
  contents: read
  pull-requests: write
```

Common findings:
- `excessive-permissions`: No `permissions:` block
- `template-injection`: Using `${{ github.event.* }}` unsafely
- `unpinned-action`: Actions not pinned to SHA
- `dangerous-triggers`: `pull_request_target` with checkout

## Dependency Security

### pip-audit - Vulnerability Scanning

Checks installed packages against the Python Advisory Database (PyPA) for known CVEs.

**Setup:**

```toml
# pyproject.toml
[dependency-groups]
audit = ["pip-audit"]
```

**Usage:**

```bash
# Audit current environment
uv run pip-audit

# Audit without installing (faster for CI)
uv run pip-audit .

# Fix automatically (upgrades vulnerable packages)
uv run pip-audit --fix
```

**In CI:**

```yaml
- name: Security audit
  run: uv run pip-audit .
```

**When vulnerabilities found:**

1. Check if the CVE affects your usage (many are in unused code paths)
2. Update the package: `uv add <package>@latest`
3. If no fix available: evaluate risk, consider alternatives, or add to ignore list

See [prek.md](./prek.md) for complete pre-commit hook configuration including security hooks.
