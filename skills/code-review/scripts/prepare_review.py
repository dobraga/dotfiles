#!/usr/bin/env python3
"""Deterministic diff preparation and adaptive grouping for the code-review skill.

Stdlib-only, Python 3.9+ compatible. Filters noise, detects high-risk manual-review
triggers, packs diffs into bounded groups, and emits bundle markdown files plus a
JSON manifest to stdout with zero LLM token usage.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
import fnmatch
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import time
from typing import Any


LOCKFILE_NAMES = frozenset({
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "npm-shrinkwrap.json",
    "uv.lock",
    "poetry.lock",
    "Cargo.lock",
    "go.sum",
    "Gemfile.lock",
    "composer.lock",
    "Pipfile.lock",
    ".terraform.lock.hcl",
})

VENDOR_BUILD_DIRS = frozenset({
    "node_modules",
    "bower_components",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "vendor",
    "target",
    "__pycache__",
    ".venv",
    "venv",
    ".terraform",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "Pods",
    ".gradle",
})

TEST_DIR_SEGMENTS = frozenset({
    "__tests__",
    "tests",
    "test",
    "testdata",
    "fixtures",
    "__snapshots__",
})

SECRET_ALLOWED_ENV_TEMPLATES = frozenset({
    ".env.example",
    ".env.sample",
    ".env.template",
})

SECRET_EXACT_NAMES = frozenset({
    ".env",
    "credentials.json",
})

SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx")

GENERATED_SUFFIXES = (".min.js", ".min.css", ".map", ".snap", "_pb2.py")

GENERATED_PATTERNS = (
    "*.generated.*",
    "*.gen.go",
    "*.pb.go",
    "*.pb.cc",
    "*.pb.h",
)

TEST_FILE_PATTERNS = (
    "*_test.go",
    "test_*.py",
    "*_test.py",
    "*.test.js",
    "*.test.jsx",
    "*.test.ts",
    "*.test.tsx",
    "*.test.mts",
    "*.test.cts",
    "*.spec.js",
    "*.spec.jsx",
    "*.spec.ts",
    "*.spec.tsx",
    "*.spec.mts",
    "*.spec.cts",
    "*_spec.rb",
    "*Test.java",
    "*Tests.java",
    "*_test.rs",
)

CRITICAL_AUTH_RE = re.compile(
    r"(^|[/_.-])(auth|acl|rbac|permissions?|security|crypto|jwt|oauth|session|token)([/_.-]|$)"
)
CRITICAL_DB_RE = re.compile(r"(^|[/_.-])(migrations?|schema)([/_.-]|$)")
CRITICAL_INFRA_RE = re.compile(r"(^|[/_.-])(k8s|kubernetes|helm)([/_.-]|$)")
CRITICAL_BILLING_RE = re.compile(
    r"(^|[/_.-])(billing|payments?|checkout|stripe)([/_.-]|$)"
)


@dataclass
class FileDiff:
    path: str
    old_path: str
    status: str  # added | modified | deleted | renamed
    insertions: int
    deletions: int
    is_binary: bool
    raw_diff: str

    @property
    def churn(self) -> int:
        return self.insertions + self.deletions


@dataclass
class Group:
    id: int
    label: str
    files: list[FileDiff]

    @property
    def changed_lines(self) -> int:
        return sum(f.churn for f in self.files)


def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _run_checked(cmd: list[str], cwd: Path, label: str) -> str:
    proc = _run(cmd, cwd)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"{label} failed (exit {proc.returncode}): {err}")
    return proc.stdout


def _git_root(repo: Path) -> Path:
    proc = _run(["git", "--no-pager", "rev-parse", "--show-toplevel"], repo)
    if proc.returncode == 0 and proc.stdout.strip():
        return Path(proc.stdout.strip()).resolve()
    return repo.resolve()


def _unquote_git_path(raw: str) -> str:
    s = raw.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        inner = s[1:-1]
        out: list[str] = []
        i = 0
        while i < len(inner):
            ch = inner[i]
            if ch == "\\" and i + 1 < len(inner):
                nxt = inner[i + 1]
                escapes = {
                    "n": "\n",
                    "t": "\t",
                    "r": "\r",
                    "\\": "\\",
                    '"': '"',
                    "a": "\a",
                    "b": "\b",
                    "f": "\f",
                    "v": "\v",
                }
                if nxt in escapes:
                    out.append(escapes[nxt])
                    i += 2
                    continue
                if i + 3 < len(inner) and all(c in "01234567" for c in inner[i + 1 : i + 4]):
                    # Collect consecutive octal bytes and decode UTF-8
                    oct_bytes = bytearray()
                    j = i
                    while (
                        j + 3 < len(inner)
                        and inner[j] == "\\"
                        and all(c in "01234567" for c in inner[j + 1 : j + 4])
                    ):
                        oct_bytes.append(int(inner[j + 1 : j + 4], 8))
                        j += 4
                    out.append(oct_bytes.decode("utf-8", errors="replace"))
                    i = j
                    continue
            out.append(ch)
            i += 1
        return "".join(out)
    return s


def _strip_diff_prefix(path: str, prefix: str) -> str:
    if path == "/dev/null":
        return path
    if path.startswith(prefix):
        return path[len(prefix) :]
    return path


def _parse_header_paths(line: str) -> tuple[str, str]:
    # Format: diff --git a/<old> b/<new> or quoted equivalents
    rest = line[len("diff --git ") :]
    tokens: list[str] = []
    i = 0
    n = len(rest)
    while i < n and len(tokens) < 2:
        while i < n and rest[i] == " ":
            i += 1
        if i >= n:
            break
        if rest[i] == '"':
            j = i + 1
            while j < n:
                if rest[j] == "\\" and j + 1 < n:
                    j += 2
                elif rest[j] == '"':
                    j += 1
                    break
                else:
                    j += 1
            tokens.append(_unquote_git_path(rest[i:j]))
            i = j
        else:
            # Handle unquoted paths; when there are no quotes and two tokens exist,
            # look for " b/" delimiter if spaces exist in paths.
            if len(tokens) == 0:
                sep = rest.find(' "b/', i)
                if sep == -1:
                    sep = rest.find(" b/", i)
                if sep != -1 and rest[i:].startswith("a/"):
                    tokens.append(rest[i:sep])
                    i = sep + 1
                    continue
            j = rest.find(" ", i)
            if j == -1:
                tokens.append(rest[i:])
                i = n
            else:
                tokens.append(rest[i:j])
                i = j
    if len(tokens) == 2:
        return _strip_diff_prefix(tokens[0], "a/"), _strip_diff_prefix(tokens[1], "b/")
    if len(tokens) == 1:
        p = _strip_diff_prefix(tokens[0], "a/")
        return p, p
    return "", ""


def parse_unified_diff(text: str) -> list[FileDiff]:
    if not text.strip():
        return []

    blocks: list[list[str]] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.startswith("diff --git "):
            if current:
                blocks.append(current)
            current = [line]
        elif current:
            current.append(line)
    if current:
        blocks.append(current)

    results: list[FileDiff] = []
    for block in blocks:
        hdr_old, hdr_new = _parse_header_paths(block[0])
        old_path = hdr_old
        new_path = hdr_new
        plus_path: str | None = None
        minus_path: str | None = None
        rename_from: str | None = None
        rename_to: str | None = None
        new_file_mode = False
        deleted_file_mode = False
        is_binary = False
        insertions = 0
        deletions = 0
        in_hunk = False

        for line in block[1:]:
            if line.startswith("@@ "):
                in_hunk = True
                continue
            if not in_hunk:
                if line.startswith("new file mode "):
                    new_file_mode = True
                elif line.startswith("deleted file mode "):
                    deleted_file_mode = True
                elif line.startswith("rename from "):
                    rename_from = _unquote_git_path(line[len("rename from ") :])
                elif line.startswith("rename to "):
                    rename_to = _unquote_git_path(line[len("rename to ") :])
                elif line.startswith("--- "):
                    raw_p = _unquote_git_path(line[4:].split("\t", 1)[0])
                    minus_path = _strip_diff_prefix(raw_p, "a/")
                elif line.startswith("+++ "):
                    raw_p = _unquote_git_path(line[4:].split("\t", 1)[0])
                    plus_path = _strip_diff_prefix(raw_p, "b/")
                elif line.startswith("GIT binary patch") or (
                    line.startswith("Binary files ") and line.endswith(" differ")
                ):
                    is_binary = True
                continue

            # Inside hunk: git may emit another hunk header or "\\ No newline at end of file"
            if line.startswith("+") and not line.startswith("+++ "):
                insertions += 1
            elif line.startswith("-") and not line.startswith("--- "):
                deletions += 1

        if rename_to:
            new_path = rename_to
        elif plus_path and plus_path != "/dev/null":
            new_path = plus_path
        elif minus_path and minus_path != "/dev/null" and (plus_path == "/dev/null" or deleted_file_mode):
            new_path = minus_path

        if rename_from:
            old_path = rename_from
        elif minus_path and minus_path != "/dev/null":
            old_path = minus_path

        if new_file_mode or minus_path == "/dev/null":
            status = "added"
        elif deleted_file_mode or plus_path == "/dev/null":
            status = "deleted"
        elif rename_from is not None or rename_to is not None:
            status = "renamed"
        else:
            status = "modified"

        results.append(
            FileDiff(
                path=new_path,
                old_path=old_path,
                status=status,
                insertions=insertions,
                deletions=deletions,
                is_binary=is_binary,
                raw_diff="\n".join(block) + "\n",
            )
        )
    return results


def _synthesize_untracked_diff(repo_root: Path, rel_path: str) -> FileDiff:
    abs_path = repo_root / rel_path
    try:
        data = abs_path.read_bytes()
    except OSError:
        return FileDiff(
            path=rel_path,
            old_path=rel_path,
            status="added",
            insertions=0,
            deletions=0,
            is_binary=True,
            raw_diff=f"diff --git a/{rel_path} b/{rel_path}\nnew file mode 100644\nBinary files /dev/null and b/{rel_path} differ\n",
        )

    if b"\x00" in data:
        return FileDiff(
            path=rel_path,
            old_path=rel_path,
            status="added",
            insertions=0,
            deletions=0,
            is_binary=True,
            raw_diff=f"diff --git a/{rel_path} b/{rel_path}\nnew file mode 100644\nBinary files /dev/null and b/{rel_path} differ\n",
        )

    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    count = len(lines)
    if count == 0:
        hunk = ""
    else:
        body = "\n".join(f"+{ln}" for ln in lines)
        hunk = f"@@ -0,0 +1,{count} @@\n{body}\n"

    raw = (
        f"diff --git a/{rel_path} b/{rel_path}\n"
        f"new file mode 100644\n"
        f"--- /dev/null\n"
        f"+++ b/{rel_path}\n"
        f"{hunk}"
    )
    return FileDiff(
        path=rel_path,
        old_path=rel_path,
        status="added",
        insertions=count,
        deletions=0,
        is_binary=False,
        raw_diff=raw,
    )


def _strip_dot_slash(path_str: str) -> str:
    while path_str.startswith("./"):
        path_str = path_str[2:]
    return path_str.lstrip("/")


def _match_glob(path_str: str, pattern: str) -> bool:
    norm_path = _strip_dot_slash(path_str)
    norm_pat = _strip_dot_slash(pattern)
    name = PurePosixPath(norm_path).name
    if "/" not in norm_pat and fnmatch.fnmatch(name, norm_pat):
        return True
    if fnmatch.fnmatch(norm_path, norm_pat):
        return True
    if norm_pat.startswith("**/") and fnmatch.fnmatch(norm_path, norm_pat[3:]):
        return True
    try:
        if PurePosixPath(norm_path).match(norm_pat):
            return True
    except ValueError:
        pass
    return False


def classify_exclusion(
    fd: FileDiff,
    include_tests: bool,
    extra_excludes: list[str],
    max_file_lines: int,
    max_file_bytes: int,
) -> str | None:
    if fd.status == "deleted" and fd.insertions == 0:
        return "deleted"
    if fd.is_binary:
        return "binary"

    posix = PurePosixPath(_strip_dot_slash(fd.path))
    name = posix.name
    parts = posix.parts

    # Secrets
    if name not in SECRET_ALLOWED_ENV_TEMPLATES:
        if (
            name in SECRET_EXACT_NAMES
            or name.startswith(".env.")
            or name.endswith(SECRET_SUFFIXES)
            or name.startswith("id_rsa")
            or name.startswith("id_ed25519")
        ):
            return "secret"

    # User-specified excludes
    for pat in extra_excludes:
        if _match_glob(fd.path, pat):
            return "user_exclude"

    # Vendor / build directories
    if any(seg in VENDOR_BUILD_DIRS for seg in parts[:-1]):
        return "vendor_or_build"

    # Lockfiles
    if name in LOCKFILE_NAMES:
        return "lockfile"

    # Generated / minified files
    if name.endswith(GENERATED_SUFFIXES) or any(
        fnmatch.fnmatch(name, pat) for pat in GENERATED_PATTERNS
    ):
        return "generated"

    # Tests (skipped by default unless --include-tests)
    if not include_tests:
        if any(seg in TEST_DIR_SEGMENTS for seg in parts[:-1]) or any(
            fnmatch.fnmatch(name, pat) for pat in TEST_FILE_PATTERNS
        ):
            return "test"

    # Size limits
    byte_size = len(fd.raw_diff.encode("utf-8", errors="replace"))
    if fd.churn > max_file_lines or byte_size > max_file_bytes:
        return "too_large"

    return None


def _is_critical_path(path: str) -> bool:
    norm = _strip_dot_slash(path)
    lower = norm.lower()
    name = PurePosixPath(norm).name
    name_lower = name.lower()

    if CRITICAL_AUTH_RE.search(lower):
        return True
    if CRITICAL_DB_RE.search(lower) or lower.endswith(".sql"):
        return True
    if (
        name_lower.startswith("dockerfile")
        or name_lower.startswith("docker-compose")
        or lower.endswith((".tf", ".tfvars"))
        or name_lower == "bitbucket-pipelines.yml"
        or CRITICAL_INFRA_RE.search(lower)
        or ".github/workflows/" in lower
    ):
        return True
    if CRITICAL_BILLING_RE.search(lower):
        return True
    return False


def detect_manual_triggers(
    reviewable: list[FileDiff],
    excluded: list[tuple[FileDiff, str]],
) -> list[dict[str, Any]]:
    triggers: list[dict[str, Any]] = []

    for fd, reason in excluded:
        if reason == "too_large":
            kb = max(1, round(len(fd.raw_diff.encode("utf-8", errors="replace")) / 1024))
            triggers.append({
                "path": fd.path,
                "reasons": ["excluded-too-large"],
                "detail": f"skipped by size cap (+{fd.insertions}/-{fd.deletions}, {kb} KiB) — not reviewed by AI",
            })

    for fd in reviewable:
        reasons: list[str] = []
        details: list[str] = []
        if _is_critical_path(fd.path):
            reasons.append("critical-path")
            details.append("touches auth/security, DB/migration, infra/CI, or billing path")
        if fd.churn >= 250 or fd.deletions >= 100:
            reasons.append("heavy-churn")
            details.append(f"high churn (+{fd.insertions}/-{fd.deletions})")
        if reasons:
            triggers.append({
                "path": fd.path,
                "reasons": reasons,
                "detail": "; ".join(details),
            })

    return triggers


def group_files(
    files: list[FileDiff],
    bundle_max_files: int,
    bundle_max_lines: int,
    max_group_files: int,
    max_group_lines: int,
) -> list[Group]:
    if not files:
        return []
    if len(files) == 1:
        return [Group(id=1, label=files[0].path, files=list(files))]

    total_churn = sum(f.churn for f in files)
    if len(files) <= bundle_max_files and total_churn <= bundle_max_lines:
        return [Group(id=1, label="small change set", files=list(files))]

    by_dir: dict[str, list[FileDiff]] = defaultdict(list)
    for fd in sorted(files, key=lambda x: x.path):
        parent = PurePosixPath(fd.path).parent.as_posix()
        by_dir[parent].append(fd)

    raw_buckets: list[tuple[str, list[FileDiff]]] = []
    for directory in sorted(by_dir):
        dir_files = by_dir[directory]
        chunk: list[FileDiff] = []
        chunk_lines = 0
        for fd in dir_files:
            if chunk and (
                len(chunk) + 1 > max_group_files or chunk_lines + fd.churn > max_group_lines
            ):
                raw_buckets.append((directory, chunk))
                chunk = []
                chunk_lines = 0
            chunk.append(fd)
            chunk_lines += fd.churn
            if fd.churn > max_group_lines:
                raw_buckets.append((directory, chunk))
                chunk = []
                chunk_lines = 0
        if chunk:
            raw_buckets.append((directory, chunk))

    # Coalesce adjacent small buckets sharing the same top-level directory
    merged: list[tuple[str, list[FileDiff]]] = []
    for directory, bucket_files in raw_buckets:
        top = PurePosixPath(directory).parts[0] if directory != "." else "."
        bucket_lines = sum(f.churn for f in bucket_files)
        if merged:
            prev_dir, prev_files = merged[-1]
            prev_top = PurePosixPath(prev_dir).parts[0] if prev_dir != "." else "."
            prev_lines = sum(f.churn for f in prev_files)
            if (
                top == prev_top
                and len(prev_files) + len(bucket_files) <= max_group_files
                and prev_lines + bucket_lines <= max_group_lines
            ):
                common = os.path.commonpath([prev_dir, directory]) or "."
                merged[-1] = (common, prev_files + bucket_files)
                continue
        merged.append((directory, bucket_files))

    label_counts: dict[str, int] = defaultdict(int)
    for directory, _ in merged:
        label_counts[directory] += 1

    seen_labels: dict[str, int] = defaultdict(int)
    groups: list[Group] = []
    for idx, (directory, g_files) in enumerate(merged, start=1):
        if label_counts[directory] > 1:
            seen_labels[directory] += 1
            label = f"{directory} (part {seen_labels[directory]})"
        else:
            label = directory
        groups.append(Group(id=idx, label=label, files=g_files))
    return groups


def _load_repo_rules(repo_root: Path) -> tuple[list[dict[str, Any]], str | None]:
    rule_path = repo_root / ".opencodereview" / "rule.json"
    if not rule_path.is_file():
        return [], None
    try:
        data = json.loads(rule_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [], f"ignored malformed .opencodereview/rule.json: {exc}"
    rules = data.get("rules")
    if not isinstance(rules, list):
        return [], "ignored .opencodereview/rule.json: 'rules' must be a list"
    valid = [
        r for r in rules
        if isinstance(r, dict) and isinstance(r.get("path"), str) and isinstance(r.get("rule"), str)
    ]
    return valid, None


def _rules_for_group(group_files_list: list[FileDiff], rules: list[dict[str, Any]]) -> list[str]:
    if not rules:
        return []
    matched: list[str] = []
    seen: set[str] = set()
    for rule_entry in rules:
        pattern = rule_entry["path"]
        body = rule_entry["rule"].strip()
        if not body or body in seen:
            continue
        if any(_match_glob(fd.path, pattern) or fd.path == pattern for fd in group_files_list):
            seen.add(body)
            matched.append(body)
    return matched


def _resolve_auto_base(repo_root: Path) -> str:
    sym = _run(
        ["git", "--no-pager", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
        repo_root,
    )
    if sym.returncode == 0 and sym.stdout.strip():
        remote_ref = sym.stdout.strip()
        short = remote_ref.split("/", 1)[-1]
        if _run(["git", "--no-pager", "rev-parse", "--verify", short], repo_root).returncode == 0:
            return short
        return remote_ref

    for candidate in ("main", "master"):
        if _run(["git", "--no-pager", "rev-parse", "--verify", candidate], repo_root).returncode == 0:
            return candidate
    raise RuntimeError("could not auto-detect base branch (tried origin/HEAD, main, master)")


def _acquire_target(args: argparse.Namespace, repo_root: Path) -> tuple[str, str, str, list[FileDiff], dict[str, Any] | None]:
    git_diff_flags = ["--no-ext-diff", "--no-textconv", "--no-color"]
    pr_context: dict[str, Any] | None = None

    if args.diff_file:
        mode = "diff-file"
        target = args.diff_file
        if args.diff_file == "-":
            raw = sys.stdin.read()
        else:
            raw = Path(args.diff_file).read_text(encoding="utf-8", errors="replace")
        return mode, target, "", parse_unified_diff(raw), None

    if args.gh_pr:
        mode = "gh-pr"
        target = args.gh_pr
        view_raw = _run_checked(
            [
                "gh",
                "pr",
                "view",
                args.gh_pr,
                "--json",
                "number,title,body,url,baseRefName,headRefName",
            ],
            repo_root,
            "gh pr view",
        )
        info = json.loads(view_raw)
        body = (info.get("body") or "").strip()
        if len(body) > 2000:
            body = body[:1997] + "..."
        pr_context = {
            "number": info.get("number"),
            "title": info.get("title", ""),
            "url": info.get("url", ""),
            "base": info.get("baseRefName", ""),
            "head": info.get("headRefName", ""),
            "body": body,
        }
        diff_raw = _run_checked(["gh", "pr", "diff", args.gh_pr], repo_root, "gh pr diff")
        return mode, target, "", parse_unified_diff(diff_raw), pr_context

    if args.commit:
        mode = "commit"
        target = args.commit
        raw = _run_checked(
            ["git", "--no-pager", "show", *git_diff_flags, "--format=", args.commit],
            repo_root,
            "git show",
        )
        return mode, target, "", parse_unified_diff(raw), None

    if args.from_ref:
        mode = "range"
        base_ref = _resolve_auto_base(repo_root) if args.from_ref == "auto" else args.from_ref
        to_ref = args.to_ref or "HEAD"
        merge_base = _run_checked(
            ["git", "--no-pager", "merge-base", base_ref, to_ref],
            repo_root,
            "git merge-base",
        ).strip()
        target = f"{base_ref}..{to_ref} (merge-base {merge_base[:12]})"
        raw = _run_checked(
            ["git", "--no-pager", "diff", *git_diff_flags, f"{merge_base}..{to_ref}"],
            repo_root,
            "git diff",
        )
        return mode, target, "", parse_unified_diff(raw), None

    # Default: workspace mode
    mode = "workspace"
    target = "workspace"
    has_head = _run(["git", "--no-pager", "rev-parse", "--verify", "HEAD"], repo_root).returncode == 0
    if has_head:
        tracked_raw = _run_checked(
            ["git", "--no-pager", "diff", *git_diff_flags, "HEAD"],
            repo_root,
            "git diff HEAD",
        )
        diffs = parse_unified_diff(tracked_raw)
    else:
        staged_raw = _run_checked(
            ["git", "--no-pager", "diff", *git_diff_flags, "--cached"],
            repo_root,
            "git diff --cached",
        )
        unstaged_raw = _run_checked(
            ["git", "--no-pager", "diff", *git_diff_flags],
            repo_root,
            "git diff",
        )
        diffs = parse_unified_diff(staged_raw + "\n" + unstaged_raw)

    untracked_raw = _run_checked(
        ["git", "--no-pager", "ls-files", "--others", "--exclude-standard"],
        repo_root,
        "git ls-files",
    )
    for rel in untracked_raw.splitlines():
        rel = rel.strip()
        if rel:
            diffs.append(_synthesize_untracked_diff(repo_root, rel))

    return mode, target, "", diffs, None


def _write_bundle(
    out_dir: Path,
    group: Group,
    all_reviewable: list[FileDiff],
    pr_context: dict[str, Any] | None,
    group_rules: list[str],
    excluded_tests: list[FileDiff] | None = None,
) -> Path:
    bundle_path = out_dir / f"group-{group.id}.md"
    group_keys = {(f.path, f.status) for f in group.files}
    others = [f for f in all_reviewable if (f.path, f.status) not in group_keys]

    parts: list[str] = [f"# Review Group {group.id}: {group.label}\n"]

    if pr_context:
        parts.append("<pr_context>")
        parts.append(f"PR #{pr_context.get('number')}: {pr_context.get('title', '')}")
        parts.append(f"URL: {pr_context.get('url', '')}")
        parts.append(f"Branches: {pr_context.get('head', '')} -> {pr_context.get('base', '')}")
        if pr_context.get("body"):
            parts.append(f"\n{pr_context['body']}")
        parts.append("</pr_context>\n")

    parts.append("<other_changed_files>")
    if others:
        for f in others:
            parts.append(f"- {f.path} (+{f.insertions}/-{f.deletions}, {f.status})")
    else:
        parts.append("(none)")
    parts.append("</other_changed_files>\n")

    if excluded_tests:
        parts.append("<changed_test_files>")
        for f in excluded_tests:
            parts.append(f"- {f.path} (+{f.insertions}/-{f.deletions}, {f.status})")
        parts.append("</changed_test_files>\n")

    if group_rules:
        parts.append("<repo_rules>")
        for rule in group_rules:
            parts.append(rule)
            parts.append("---")
        parts.append("</repo_rules>\n")

    parts.append("<review_files>")
    for f in group.files:
        parts.append(
            f'<file path="{f.path}" status="{f.status}" churn="+{f.insertions}/-{f.deletions}">'
        )
        parts.append("```diff")
        parts.append(f.raw_diff.rstrip("\n"))
        parts.append("```")
        parts.append("</file>\n")
    parts.append("</review_files>\n")

    bundle_path.write_text("\n".join(parts), encoding="utf-8")
    return bundle_path


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Prepare filtered, grouped diff bundles for the code-review skill."
    )
    target = parser.add_mutually_exclusive_group()
    target.add_argument(
        "--mode",
        choices=("workspace",),
        help="Review workspace changes (default if no target flag is set).",
    )
    target.add_argument(
        "--from",
        dest="from_ref",
        help="Base git ref for range review (use 'auto' to detect main/master).",
    )
    target.add_argument("--commit", help="Single commit SHA to review.")
    target.add_argument("--gh-pr", help="GitHub PR number or URL (via gh CLI).")
    target.add_argument("--diff-file", help="Path to pre-fetched unified diff (or '-' for stdin).")

    parser.add_argument("--to", dest="to_ref", default="HEAD", help="Target ref for --from (default: HEAD).")
    parser.add_argument("--repo", default=".", help="Repository path (default: cwd).")
    parser.add_argument("--include-tests", action="store_true", help="Include test/fixture files in review.")
    parser.add_argument("--exclude", action="append", default=[], help="Additional glob pattern to exclude.")
    parser.add_argument("--max-file-lines", type=int, default=1500, help="Max changed lines per file (default: 1500).")
    parser.add_argument("--max-file-bytes", type=int, default=122880, help="Max diff bytes per file (default: 122880).")
    parser.add_argument("--bundle-max-files", type=int, default=4, help="Small-changeset bundle file cap (default: 4).")
    parser.add_argument("--bundle-max-lines", type=int, default=200, help="Small-changeset bundle line cap (default: 200).")
    parser.add_argument("--max-group-files", type=int, default=8, help="Max files per group (default: 8).")
    parser.add_argument("--max-group-lines", type=int, default=400, help="Max changed lines per group (default: 400).")
    parser.add_argument("--out-dir", help="Output directory for group bundles (default: ~/.cache/code-review/<run>).")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    repo_arg = Path(args.repo).resolve()
    repo_root = _git_root(repo_arg) if not args.diff_file else repo_arg

    try:
        mode, target, _, all_diffs, pr_context = _acquire_target(args, repo_root)
    except RuntimeError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    reviewable: list[FileDiff] = []
    excluded: list[tuple[FileDiff, str]] = []
    excluded_counts: dict[str, int] = defaultdict(int)

    for fd in all_diffs:
        reason = classify_exclusion(
            fd,
            include_tests=args.include_tests,
            extra_excludes=args.exclude,
            max_file_lines=args.max_file_lines,
            max_file_bytes=args.max_file_bytes,
        )
        if reason is None:
            reviewable.append(fd)
        else:
            excluded.append((fd, reason))
            excluded_counts[reason] += 1

    manual_triggers = detect_manual_triggers(reviewable, excluded)
    excluded_tests = [fd for fd, reason in excluded if reason == "test"]
    groups = group_files(
        reviewable,
        bundle_max_files=args.bundle_max_files,
        bundle_max_lines=args.bundle_max_lines,
        max_group_files=args.max_group_files,
        max_group_lines=args.max_group_lines,
    )

    run_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
    out_dir = Path(args.out_dir).expanduser().resolve() if args.out_dir else (
        Path.home() / ".cache" / "code-review" / run_id
    )

    rules, rule_warning = _load_repo_rules(repo_root)
    group_entries: list[dict[str, Any]] = []
    if groups:
        out_dir.mkdir(parents=True, exist_ok=True)
        for g in groups:
            matched_rules = _rules_for_group(g.files, rules)
            bpath = _write_bundle(
                out_dir, g, reviewable, pr_context, matched_rules, excluded_tests=excluded_tests
            )
            group_entries.append({
                "id": g.id,
                "label": g.label,
                "files": [f.path for f in g.files],
                "changed_lines": g.changed_lines,
                "bundle_path": str(bpath),
            })

    manifest_pr = None
    if pr_context:
        manifest_pr = {k: v for k, v in pr_context.items() if k != "body"}

    manifest: dict[str, Any] = {
        "run_dir": str(out_dir),
        "mode": mode,
        "target": target,
        "repo_root": str(repo_root),
        "pr_context": manifest_pr,
        "reviewable_count": len(reviewable),
        "excluded_counts": dict(sorted(excluded_counts.items())),
        "excluded_files": [{"path": fd.path, "reason": r} for fd, r in excluded],
        "manual_review_triggers": manual_triggers,
        "groups": group_entries,
    }
    if rule_warning:
        manifest["warning"] = rule_warning

    if groups:
        (out_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )

    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
