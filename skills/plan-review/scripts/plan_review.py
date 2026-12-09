#!/usr/bin/env python3
"""Plan-review config and cross-agent delegation helper CLI.

Manages v2 per-harness profiles at ~/.config/plan-review/config.json for the
4 plan-review slots (comprehension, implementation_readiness, zoom_out, apply)
and delegates external slots to herdr_delegate.py.
"""

from __future__ import annotations

import argparse
import contextlib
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

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "plan-review" / "config.json"
CONFIG_VERSION = 2
VALID_SLOTS = ("comprehension", "implementation_readiness", "zoom_out", "apply")
READ_ONLY_SLOTS = frozenset({"comprehension", "implementation_readiness", "zoom_out"})
LENS_FILES = {
    "comprehension": "comprehension.md",
    "implementation_readiness": "implementation-readiness.md",
    "zoom_out": "zoom-out.md",
}
LENS_SHORT = {
    "comprehension": "comp",
    "implementation_readiness": "impl",
    "zoom_out": "zoom",
}
NON_OSC_AGENTS = frozenset({"opencode", "custom"})


def resolve_config_path(cli_config: str | None = None) -> Path:
    """Resolve plan-review config path from CLI flag, env var, or default."""
    if cli_config:
        return Path(cli_config).expanduser()
    env_cfg = os.environ.get("PLAN_REVIEW_CONFIG")
    if env_cfg:
        return Path(env_cfg).expanduser()
    return DEFAULT_CONFIG_PATH


def validate_profile(profile: Any, *, harness: str | None = None) -> dict[str, Any]:
    """Validate and normalize a single harness plan-review profile."""
    if not isinstance(profile, dict):
        raise ValueError("plan-review profile must be a JSON object")
    extra = sorted(set(profile.keys()) - set(VALID_SLOTS))
    if extra:
        raise ValueError(f"unknown plan-review slot(s): {', '.join(extra)}")
    normalized: dict[str, Any] = {}
    for slot in VALID_SLOTS:
        if slot not in profile:
            raise ValueError(f"missing required plan-review slot: {slot!r}")
        normalized[slot] = hd._validate_slot(profile.get(slot), slot, harness=harness)
    return normalized


def load_config_store(config_path: Path) -> dict[str, Any]:
    """Load v2 plan-review store, returning an empty store when missing or invalid."""
    return hd.load_v2_store(config_path, version=CONFIG_VERSION)


def load_config(config_path: Path, harness: str) -> dict[str, Any] | None:
    """Load the saved plan-review profile for a specific harness."""
    return hd.load_v2_profile(config_path, harness, version=CONFIG_VERSION)


def save_config(profile: dict[str, Any], config_path: Path, harness: str) -> Path:
    """Validate and atomically save one harness's plan-review profile in the v2 store."""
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


def short_terminal_name(slug: str, round_num: int, slot: str) -> str:
    """Build a valid <=32-char hc terminal name for a plan-review lens."""
    if slot not in LENS_SHORT:
        raise ValueError(f"unsupported reviewer slot: {slot!r}")
    clean = slug.strip().lower()
    if clean.startswith("plan-"):
        clean = clean[len("plan-") :]
    clean = re.sub(r"[^a-z0-9_-]+", "-", clean).strip("-_")
    clean = re.sub(r"^[^a-z0-9]+", "", clean) or "plan"
    return f"pr-{clean[:16].rstrip('-_') or 'plan'}-r{round_num}-{LENS_SHORT[slot]}"


def build_lens_prompt(
    slot: str,
    plan_path: str,
    spec_path: str,
    repo_root: str,
    *,
    skill_dir: Path,
    round_num: int = 1,
    round2_edits: str | None = None,
) -> str:
    """Build the verbatim goldfish reviewer prompt for a lens."""
    if slot not in LENS_FILES:
        raise ValueError(f"unsupported reviewer slot: {slot!r}")
    prompt = (
        "You are a fresh, read-only plan reviewer with no conversation history; do not ask questions. "
        f"Read {skill_dir / 'agents' / LENS_FILES[slot]} and follow it exactly. "
        f"Plan: {plan_path} (read all of it). "
        f"Spec: {spec_path} (read all of it; it is part of the plan; prefix each Scope with plan: or spec:). "
        f"Repository root: {repo_root} (read and search it; never edit or write files, never run commands that change files). "
        "Return your report as your final message."
    )
    if round_num == 2 and round2_edits:
        prompt += (
            " Round 2: skip the prelude; report only defects in these applied edits or caused by them "
            f"(a count, range, id, name or rule elsewhere in the plan or spec that no longer matches): {round2_edits}"
        )
    return prompt


def discover_env(
    config_path: Path, harness: str | None = None, *, include_models: bool | None = None
) -> dict[str, Any]:
    """Discover caller harness, installed CLIs/models, hc state, and plan-review config."""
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


def cmd_launch(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    try:
        hc_bin = hd.find_binary("hc")
        harness = hd.detect_harness(args.harness, hc_bin)
        profile = load_config(cfg, harness)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if profile is None:
        print(
            json.dumps(
                {
                    "error": f"no plan-review config for harness {harness!r} at {cfg}; run save-config"
                }
            ),
            file=sys.stderr,
        )
        return 2

    slot_cfg = profile.get(args.slot)
    if not isinstance(slot_cfg, dict) or slot_cfg.get("agent") == "current":
        print(
            json.dumps(
                {
                    "error": (
                        f"slot {args.slot!r} uses 'current' and must run as a native subagent, "
                        "not via herdr-delegate"
                    )
                }
            ),
            file=sys.stderr,
        )
        return 2

    hd_argv = [
        "--harness",
        harness,
        "launch",
        "--name",
        args.name,
        "--cwd",
        args.cwd,
        "--role",
        "worker",
        "--task-id",
        args.slot,
        "--agent",
        slot_cfg["agent"],
    ]
    if slot_cfg.get("model"):
        hd_argv.extend(["--model", slot_cfg["model"]])
    if slot_cfg.get("effort"):
        hd_argv.extend(["--effort", slot_cfg["effort"]])
    if slot_cfg.get("on"):
        hd_argv.extend(["--on", slot_cfg["on"]])
    if slot_cfg["agent"] == "custom":
        hd_argv.extend(["--custom-cmd", json.dumps(slot_cfg["cmd"])])
    if args.slot in READ_ONLY_SLOTS:
        hd_argv.append("--read-only")
    if args.prompt is not None:
        hd_argv.extend(["--prompt", args.prompt])
    if args.prompt_file is not None:
        hd_argv.extend(["--prompt-file", args.prompt_file])
    if args.reply_file is not None:
        hd_argv.extend(["--reply-file", args.reply_file])
    if args.no_parent:
        hd_argv.append("--no-parent")
    if args.no_inline_prompt:
        hd_argv.append("--no-inline-prompt")
    if args.wait_ready_timeout is not None:
        hd_argv.extend(["--wait-ready-timeout", str(args.wait_ready_timeout)])
    if args.dry_run:
        hd_argv.append("--dry-run")

    return int(hd.main(hd_argv))


def cmd_launch_round(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    lenses = [x.strip() for x in args.lenses.split(",") if x.strip()]
    if not lenses or any(x not in READ_ONLY_SLOTS for x in lenses):
        print(
            json.dumps(
                {"error": f"--lenses must be comma-separated values from {sorted(READ_ONLY_SLOTS)}, got {args.lenses!r}"}
            ),
            file=sys.stderr,
        )
        return 2

    round2_edits = args.round2_edits
    if args.round2_edits_file:
        try:
            round2_edits = Path(args.round2_edits_file).read_text(encoding="utf-8")
        except OSError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2

    try:
        hc_bin = hd.find_binary("hc")
        harness = hd.detect_harness(args.harness, hc_bin)
        profile = load_config(cfg, harness)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if profile is None:
        print(
            json.dumps(
                {"error": f"no plan-review config for harness {harness!r} at {cfg}; run save-config"}
            ),
            file=sys.stderr,
        )
        return 2

    skill_dir = Path(__file__).resolve().parents[1]
    prompt_dir = Path(args.prompt_dir)
    parent_hc_id = os.environ.get("HC_TERMINAL_ID") or None
    native: list[dict[str, Any]] = []
    external: list[dict[str, Any]] = []
    had_failure = False

    for lens in lenses:
        slot_cfg = profile.get(lens)
        if not isinstance(slot_cfg, dict):
            print(json.dumps({"error": f"missing slot {lens!r} in config"}), file=sys.stderr)
            return 2

        prompt = build_lens_prompt(
            lens,
            args.plan,
            args.spec,
            args.cwd,
            skill_dir=skill_dir,
            round_num=args.round,
            round2_edits=round2_edits,
        )
        agent = slot_cfg["agent"]
        if agent == "current":
            native.append(
                {
                    "slot": lens,
                    "agent": "current",
                    "model": slot_cfg.get("model"),
                    "effort": slot_cfg.get("effort"),
                    "prompt": prompt,
                }
            )
            continue

        term_name = short_terminal_name(args.slug, args.round, lens)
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

        hd_argv = [
            "--harness",
            harness,
            "launch",
            "--name",
            term_name,
            "--cwd",
            args.cwd,
            "--role",
            "worker",
            "--task-id",
            lens,
            "--agent",
            agent,
            "--read-only",
            "--prompt-file",
            str(prompt_file),
            "--reply-file",
            str(reply_file),
        ]
        if slot_cfg.get("model"):
            hd_argv.extend(["--model", slot_cfg["model"]])
        if slot_cfg.get("effort"):
            hd_argv.extend(["--effort", slot_cfg["effort"]])
        if slot_cfg.get("on"):
            hd_argv.extend(["--on", slot_cfg["on"]])
        if agent == "custom":
            hd_argv.extend(["--custom-cmd", json.dumps(slot_cfg["cmd"])])
        if args.dry_run:
            hd_argv.append("--dry-run")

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
            external.append({"slot": lens, "terminal": term_name, "error": err_obj})
        else:
            launch_obj = json.loads(buf_out.getvalue())
            launch_obj["slot"] = lens
            launch_obj["prompt_file"] = str(prompt_file)
            external.append(launch_obj)

    print(
        json.dumps(
            {
                "round": args.round,
                "slug": args.slug,
                "harness": harness,
                "native": native,
                "external": external,
            },
            indent=2,
        )
    )
    return 1 if had_failure else 0


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for plan_review."""
    parser = argparse.ArgumentParser(description="Plan-review config and delegation helper")
    parser.add_argument("--config", help="Override config.json path")
    parser.add_argument(
        "--harness",
        help="Override caller harness profile name (agy|claude|opencode|codex|default)",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_disc = sub.add_parser(
        "discover",
        help="Discover caller harness, installed agents/models, hc and plan-review config",
    )
    disc_grp = p_disc.add_mutually_exclusive_group()
    disc_grp.add_argument("--with-models", action="store_true", help="Probe live model/template/machine lists")
    disc_grp.add_argument("--no-models", action="store_true", help="Skip live model/template/machine probes")
    p_disc.set_defaults(func=cmd_discover)

    p_save = sub.add_parser(
        "save-config",
        help="Validate and save plan-review profile for the active harness",
    )
    p_save.add_argument("json_input", help="JSON string or '-' for stdin")
    p_save.set_defaults(func=cmd_save_config)

    p_launch = sub.add_parser(
        "launch",
        help="Launch an external plan-review slot via herdr_delegate",
    )
    p_launch.add_argument(
        "--slot",
        required=True,
        choices=VALID_SLOTS,
        help="Slot to launch (comprehension|implementation_readiness|zoom_out|apply)",
    )
    p_launch.add_argument("--name", required=True, help="Unique hc terminal name (<=32 chars)")
    p_launch.add_argument("--cwd", default=".", help="Working directory")
    p_launch.add_argument("--prompt", help="Initial prompt text")
    p_launch.add_argument("--prompt-file", help="Path to file containing initial prompt")
    p_launch.add_argument("--reply-file", help="Path for worker's structured reply")
    p_launch.add_argument("--no-parent", action="store_true", help="Pass --no-parent to hc run")
    p_launch.add_argument(
        "--no-inline-prompt",
        action="store_true",
        help="Wait for readiness then send prompt via hc send",
    )
    p_launch.add_argument(
        "--wait-ready-timeout",
        type=int,
        default=30,
        help="Readiness timeout in seconds",
    )
    p_launch.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned command without launching",
    )
    p_launch.set_defaults(func=cmd_launch)

    p_round = sub.add_parser(
        "launch-round",
        help="Launch all reviewer lenses for a plan-review round in one call",
    )
    p_round.add_argument("--plan", required=True, help="Absolute path to plan file")
    p_round.add_argument("--spec", default="none", help="Absolute path to legacy spec or 'none'")
    p_round.add_argument("--cwd", default=".", help="Repository root")
    p_round.add_argument("--slug", required=True, help="Plan slug for short terminal names")
    p_round.add_argument("--round", type=int, choices=(1, 2), default=1, help="Review round (1 or 2)")
    p_round.add_argument(
        "--lenses",
        default="comprehension,implementation_readiness",
        help="Comma-separated reviewer slots to launch",
    )
    p_round.add_argument("--round2-edits", help="Applied edits text for Round 2")
    p_round.add_argument("--round2-edits-file", help="File containing applied edits text for Round 2")
    p_round.add_argument(
        "--prompt-dir",
        default=str(Path(tempfile.gettempdir()) / "herdr-delegate"),
        help="Directory for generated prompt and reply files",
    )
    p_round.add_argument("--dry-run", action="store_true", help="Print planned launches without spawning")
    p_round.set_defaults(func=cmd_launch_round)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
