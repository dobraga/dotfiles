#!/usr/bin/env python3
"""Code-review config and cross-agent delegation helper CLI.

Manages v2 per-harness profiles at ~/.config/code-review/config.json for the
two read-only code-review slots (reviewer, fact_checker) and batches stage
launches through herdr_delegate.py.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any


def _load_herdr_delegate() -> Any:
    if "herdr_delegate" in sys.modules:
        return sys.modules["herdr_delegate"]
    script_path = (
        Path(__file__).resolve().parents[2]
        / "herdr-delegate"
        / "scripts"
        / "herdr_delegate.py"
    )
    spec = importlib.util.spec_from_file_location("herdr_delegate", script_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"unable to load herdr_delegate from {script_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["herdr_delegate"] = module
    spec.loader.exec_module(module)
    return module


hd = _load_herdr_delegate()

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "code-review" / "config.json"
CONFIG_VERSION = 2
VALID_SLOTS = ("reviewer", "fact_checker")
READ_ONLY_SLOTS = frozenset({"reviewer", "fact_checker"})
NON_OSC_AGENTS = frozenset({"opencode", "custom"})
STAGE_SLOTS = {"review": "reviewer", "fact-check": "fact_checker"}
STAGE_SHORT = {"review": "r", "fact-check": "fc"}
DEFECT_HEADING_RE = re.compile(r"^### F\d+\b")
STOP_HEADING_RE = re.compile(r"^##\s+(Unverified Obligations|Needs Manual Review)\b")
ANY_HEADING_RE = re.compile(r"^#{1,3}\s")

STAGE1_PROMPT = (
    "You are a fresh, read-only code reviewer with no conversation history; do not ask questions. "
    "Read {reviewer_path} and follow it exactly. "
    "Bundle: {bundle_path} (read all of it). "
    "Repository root: {repo_root} (use only for targeted on-demand lookups, max 6 calls; "
    "never run git checkout/reset or edit/write files, never run other mutating commands). "
    "Context: {context}. Return your report as your final message."
)

STAGE2_PROMPT = (
    "You are a fresh, diff-only fact-checker with no conversation history; do not ask questions. "
    "Read {checker_path} and follow it exactly. "
    "Bundle: {bundle_path} (read ONLY this file; do not read or search any other repo files). "
    "Candidate findings:\n{candidates}\nReturn your verdict as your final message."
)


def resolve_config_path(cli_config: str | None = None) -> Path:
    """Resolve code-review config path from CLI flag, env var, or default."""
    if cli_config:
        return Path(cli_config).expanduser()
    env_cfg = os.environ.get("CODE_REVIEW_CONFIG")
    if env_cfg:
        return Path(env_cfg).expanduser()
    return DEFAULT_CONFIG_PATH


def validate_profile(profile: Any, *, harness: str | None = None) -> dict[str, Any]:
    """Validate and normalize a single harness code-review profile."""
    if not isinstance(profile, dict):
        raise ValueError("code-review profile must be a JSON object")
    extra = sorted(set(profile.keys()) - set(VALID_SLOTS))
    if extra:
        raise ValueError(f"unknown code-review slot(s): {', '.join(extra)}")
    normalized: dict[str, Any] = {}
    for slot in VALID_SLOTS:
        if slot not in profile:
            raise ValueError(f"missing required code-review slot: {slot!r}")
        normalized[slot] = hd._validate_slot(profile.get(slot), slot, harness=harness)
    return normalized


def load_config_store(config_path: Path) -> dict[str, Any]:
    """Load the v2 code-review store, returning an empty store when missing or invalid."""
    return hd.load_v2_store(config_path, version=CONFIG_VERSION)


def load_config(config_path: Path, harness: str) -> dict[str, Any] | None:
    """Load the saved code-review profile for a specific harness."""
    return hd.load_v2_profile(config_path, harness, version=CONFIG_VERSION)


def save_config(profile: dict[str, Any], config_path: Path, harness: str) -> Path:
    """Validate and atomically save one harness's code-review profile in the v2 store."""
    normalized = validate_profile(profile, harness=harness)
    return hd.save_v2_profile(
        config_path,
        harness,
        normalized,
        tmp_prefix=".config-",
        version=CONFIG_VERSION,
    )


def analyze_delegation(profile: dict[str, Any] | None) -> tuple[bool, list[str]]:
    """Determine whether a profile needs herdr-delegate and which slots are external."""
    if not profile:
        return False, []
    external: list[str] = []
    for slot_name in VALID_SLOTS:
        slot = profile.get(slot_name)
        if isinstance(slot, dict) and slot.get("agent") != "current":
            external.append(slot_name)
    return bool(external), external


def profile_warnings(profile: dict[str, Any] | None) -> list[str]:
    """Return non-fatal configuration warnings."""
    return []


def short_terminal_name(run_tag: str, stage: str, group_id: int | str) -> str:
    """Build a valid <=32-char hc terminal name for a code-review stage group."""
    if stage not in STAGE_SHORT:
        raise ValueError(f"unsupported stage: {stage!r}")
    tag = re.sub(r"[^a-z0-9]", "", str(run_tag).strip().lower())[:6] or "run"
    gid = re.sub(r"[^a-z0-9]", "", str(group_id).strip().lower()) or "0"
    name = f"cr-{tag}-{STAGE_SHORT[stage]}-g{gid}"
    if len(name) > 32 or not hd.HC_NAME_RE.match(name):
        raise ValueError(f"cannot build valid hc terminal name from {run_tag!r} / {group_id!r}")
    return name


def extract_defect_blocks(text: str) -> str:
    """Extract only the `### F<n>` blocks, stopping before unscored sections."""
    blocks: list[str] = []
    current: list[str] | None = None
    for line in text.splitlines():
        if STOP_HEADING_RE.match(line):
            break
        if DEFECT_HEADING_RE.match(line):
            if current is not None:
                blocks.append("\n".join(current).strip("\n"))
            current = [line]
            continue
        if current is not None:
            if ANY_HEADING_RE.match(line):
                blocks.append("\n".join(current).strip("\n"))
                current = None
                continue
            current.append(line)
    if current is not None:
        blocks.append("\n".join(current).strip("\n"))
    return "\n\n".join(block for block in blocks if block.strip())


def _summarize_pr_context(pr_context: Any) -> str:
    if not isinstance(pr_context, dict):
        return "none"
    title = str(pr_context.get("title") or "").strip()
    url = str(pr_context.get("url") or "").strip()
    number = pr_context.get("number")
    summary = ""
    if number:
        summary = f"PR #{number}: "
    summary += title
    if url:
        summary = f"{summary} ({url})" if summary else url
    return summary or "none"


def build_reviewer_prompt(
    bundle_path: str,
    repo_root: str,
    *,
    skill_dir: Path,
    context: str | None = None,
    pr_context: dict[str, Any] | None = None,
) -> str:
    """Build the verbatim Stage 1 reviewer prompt."""
    summary = (context or "").strip() or _summarize_pr_context(pr_context)
    return STAGE1_PROMPT.format(
        reviewer_path=skill_dir / "agents" / "reviewer.md",
        bundle_path=bundle_path,
        repo_root=repo_root,
        context=summary,
    )


def build_fact_checker_prompt(
    bundle_path: str, candidates_text: str, *, skill_dir: Path
) -> str:
    """Build the verbatim Stage 2 fact-checker prompt from Stage 1 defect blocks."""
    candidates = extract_defect_blocks(candidates_text)
    return STAGE2_PROMPT.format(
        checker_path=skill_dir / "agents" / "fact-checker.md",
        bundle_path=bundle_path,
        candidates=candidates,
    )


def discover_env(
    config_path: Path, harness: str | None = None, *, include_models: bool | None = None
) -> dict[str, Any]:
    """Discover caller harness, installed CLIs/models, hc state, and code-review config."""
    current_harness = hd.detect_harness(harness, hd.find_binary("hc"))
    store = load_config_store(config_path)
    profile = store["profiles"].get(current_harness)
    if not isinstance(profile, dict):
        profile = None
    probe_models = (profile is None) if include_models is None else bool(include_models)

    caps = hd.discover_capabilities(harness=current_harness, include_models=probe_models)
    needs_delegate, external_slots = analyze_delegation(profile)

    return {
        "config_path": str(config_path),
        "current_harness": current_harness,
        "all_harnesses": sorted(store["profiles"].keys()),
        "saved_config": profile,
        "models_probed": caps["models_probed"],
        "needs_delegate": needs_delegate,
        "external_slots": external_slots,
        "hc_available": caps["hc_available"],
        "hc_path": caps["hc_path"],
        "hc_terminal_id": caps["hc_terminal_id"],
        "hc_templates": caps["hc_templates"],
        "hc_machines": caps["hc_machines"],
        "agents": caps["agents"],
    }


def cmd_discover(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    include_models: bool | None = None
    if args.with_models:
        include_models = True
    elif args.no_models:
        include_models = False
    try:
        info = discover_env(cfg, harness=args.harness, include_models=include_models)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(info, indent=2))
    return 0


def cmd_save_config(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    raw = sys.stdin.read() if args.json_input == "-" else args.json_input
    try:
        harness = hd.detect_harness(args.harness, hd.find_binary("hc"))
        data = json.loads(raw)
        normalized = validate_profile(data, harness=harness)
        hd.validate_slots_capabilities(
            [(slot, normalized[slot]) for slot in VALID_SLOTS],
            harness=harness,
        )
        saved_path = save_config(normalized, cfg, harness=harness)
    except (json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    saved_profile = load_config(saved_path, harness)
    needs_delegate, external_slots = analyze_delegation(saved_profile)
    print(
        json.dumps(
            {
                "saved": str(saved_path),
                "harness": harness,
                "config": saved_profile,
                "needs_delegate": needs_delegate,
                "external_slots": external_slots,
                "warnings": profile_warnings(saved_profile),
            },
            indent=2,
        )
    )
    return 0


def _read_manifest(manifest_path: str) -> dict[str, Any]:
    data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("manifest must be a JSON object")
    groups = data.get("groups")
    if not isinstance(groups, list):
        raise ValueError("manifest.groups must be a JSON array")
    return data


def _group_bundle_path(group: Any, group_id: Any) -> str:
    if not isinstance(group, dict) or not group.get("bundle_path"):
        raise ValueError(f"manifest group {group_id!r} is missing bundle_path")
    return str(group["bundle_path"])


def _stage_prompt(
    stage: str,
    group_id: Any,
    bundle_path: str,
    repo_root: str,
    *,
    skill_dir: Path,
    context: str | None,
    pr_context: dict[str, Any] | None,
    candidates_dir: Path,
) -> str | None:
    if stage == "review":
        return build_reviewer_prompt(
            bundle_path,
            repo_root,
            skill_dir=skill_dir,
            context=context,
            pr_context=pr_context,
        )
    candidates_path = candidates_dir / f"group-{group_id}.md"
    if not candidates_path.is_file():
        return None
    candidates_text = candidates_path.read_text(encoding="utf-8")
    if not extract_defect_blocks(candidates_text):
        return None
    return build_fact_checker_prompt(bundle_path, candidates_text, skill_dir=skill_dir)


def _external_argv(
    harness: str,
    terminal: str,
    cwd: str,
    slot: str,
    slot_cfg: dict[str, Any],
    prompt_file: Path,
    reply_file: Path,
    dry_run: bool,
) -> list[str]:
    agent = slot_cfg["agent"]
    argv = [
        "--harness",
        harness,
        "launch",
        "--name",
        terminal,
        "--cwd",
        cwd,
        "--role",
        "worker",
        "--task-id",
        slot,
        "--agent",
        agent,
        "--read-only",
        "--prompt-file",
        str(prompt_file),
        "--reply-file",
        str(reply_file),
    ]
    if slot_cfg.get("model"):
        argv.extend(["--model", slot_cfg["model"]])
    if slot_cfg.get("effort"):
        argv.extend(["--effort", slot_cfg["effort"]])
    if slot_cfg.get("on"):
        argv.extend(["--on", slot_cfg["on"]])
    if agent == "custom":
        argv.extend(["--custom-cmd", json.dumps(slot_cfg["cmd"])])
    if dry_run:
        argv.append("--dry-run")
    return argv


def cmd_launch_stage(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    stage = args.stage
    slot = STAGE_SLOTS[stage]

    try:
        manifest = _read_manifest(args.manifest)
        run_dir = Path(str(manifest.get("run_dir") or ""))
        if not str(run_dir):
            raise ValueError("manifest.run_dir is required")
        repo_root = str(manifest.get("repo_root") or ".")
        groups = manifest["groups"]
        pr_context = manifest.get("pr_context")
        if not isinstance(pr_context, dict):
            pr_context = None
        candidates_dir = (
            Path(args.candidates_dir).expanduser()
            if args.candidates_dir
            else run_dir / "candidates"
        )
        hc_bin = hd.find_binary("hc")
        harness = hd.detect_harness(args.harness, hc_bin)
        profile = load_config(cfg, harness)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if profile is None:
        print(
            json.dumps(
                {"error": f"no code-review config for harness {harness!r} at {cfg}; run save-config"}
            ),
            file=sys.stderr,
        )
        return 2

    slot_cfg = profile.get(slot)
    if not isinstance(slot_cfg, dict):
        print(json.dumps({"error": f"missing slot {slot!r} in config"}), file=sys.stderr)
        return 2

    skill_dir = Path(__file__).resolve().parents[1]
    prompt_dir = Path(args.prompt_dir)
    parent_hc_id = os.environ.get("HC_TERMINAL_ID") or None
    run_tag = hashlib.sha1(run_dir.name.encode()).hexdigest()[:6]
    agent = slot_cfg["agent"]
    native: list[dict[str, Any]] = []
    external: list[dict[str, Any]] = []
    had_failure = False

    for group in groups:
        if not isinstance(group, dict):
            print(json.dumps({"error": "manifest.groups entries must be objects"}), file=sys.stderr)
            return 2
        gid = group.get("id")
        try:
            bundle_path = _group_bundle_path(group, gid)
            prompt = _stage_prompt(
                stage,
                gid,
                bundle_path,
                repo_root,
                skill_dir=skill_dir,
                context=args.context,
                pr_context=pr_context,
                candidates_dir=candidates_dir,
            )
        except OSError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        if prompt is None:
            continue

        if agent == "current":
            native.append(
                {
                    "stage": stage,
                    "slot": slot,
                    "group_id": gid,
                    "bundle_path": bundle_path,
                    "agent": "current",
                    "model": slot_cfg.get("model"),
                    "effort": slot_cfg.get("effort"),
                    "prompt": prompt,
                }
            )
            continue

        try:
            term_name = short_terminal_name(run_tag, stage, gid)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        prompt_dir.mkdir(parents=True, exist_ok=True)
        prompt_file = prompt_dir / f"{term_name}.prompt.md"
        reply_file = prompt_dir / f"{term_name}.md"
        full_prompt = prompt
        if agent in NON_OSC_AGENTS:
            transport = f"Write your report to {reply_file} (if writable)"
            if parent_hc_id:
                transport += f'; then notify: hc send {parent_hc_id} "Done ({term_name})"'
            full_prompt = f"{prompt}\n\n{transport}."
        prompt_file.write_text(full_prompt + "\n", encoding="utf-8")

        hd_argv = _external_argv(
            harness,
            term_name,
            repo_root,
            slot,
            slot_cfg,
            prompt_file,
            reply_file,
            args.dry_run,
        )
        buf_out = io.StringIO()
        buf_err = io.StringIO()
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            rc = int(hd.main(hd_argv))
        if rc != 0:
            had_failure = True
            err_msg = buf_err.getvalue().strip() or buf_out.getvalue().strip()
            try:
                err_obj = json.loads(err_msg)
            except json.JSONDecodeError:
                err_obj = {"error": err_msg or f"launch failed with exit {rc}"}
            external.append(
                {
                    "stage": stage,
                    "slot": slot,
                    "group_id": gid,
                    "bundle_path": bundle_path,
                    "terminal": term_name,
                    "error": err_obj,
                }
            )
            continue
        launch_obj = json.loads(buf_out.getvalue())
        launch_obj["stage"] = stage
        launch_obj["slot"] = slot
        launch_obj["group_id"] = gid
        launch_obj["bundle_path"] = bundle_path
        launch_obj["prompt_file"] = str(prompt_file)
        external.append(launch_obj)

    print(
        json.dumps(
            {
                "stage": stage,
                "harness": harness,
                "native": native,
                "external": external,
            },
            indent=2,
        )
    )
    return 1 if had_failure else 0


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for code_review."""
    parser = argparse.ArgumentParser(description="Code-review config and delegation helper")
    parser.add_argument("--config", help="Override config.json path")
    parser.add_argument(
        "--harness",
        help="Override caller harness profile name (agy|claude|opencode|codex|default)",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_disc = sub.add_parser(
        "discover",
        help="Discover caller harness, installed agents/models, hc and code-review config",
    )
    disc_grp = p_disc.add_mutually_exclusive_group()
    disc_grp.add_argument("--with-models", action="store_true", help="Probe live model/template/machine lists")
    disc_grp.add_argument("--no-models", action="store_true", help="Skip live model/template/machine probes")
    p_disc.set_defaults(func=cmd_discover)

    p_save = sub.add_parser(
        "save-config",
        help="Validate and save code-review profile for the active harness",
    )
    p_save.add_argument("json_input", help="JSON string or '-' for stdin")
    p_save.set_defaults(func=cmd_save_config)

    p_stage = sub.add_parser(
        "launch-stage",
        help="Launch every review or fact-check group for a prepared run in one call",
    )
    p_stage.add_argument(
        "--stage",
        required=True,
        choices=("review", "fact-check"),
        help="Stage to launch (review|fact-check)",
    )
    p_stage.add_argument("--manifest", required=True, help="Path to prepare_review manifest.json")
    p_stage.add_argument("--context", help="Optional 1-3 sentence intent summary for Stage 1")
    p_stage.add_argument(
        "--candidates-dir",
        help="Directory holding group-<id>.md Stage 1 defect blocks (fact-check only)",
    )
    p_stage.add_argument(
        "--prompt-dir",
        default=str(Path(tempfile.gettempdir()) / "herdr-delegate"),
        help="Directory for generated prompt and reply files",
    )
    p_stage.add_argument("--dry-run", action="store_true", help="Print planned launches without spawning")
    p_stage.set_defaults(func=cmd_launch_stage)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
