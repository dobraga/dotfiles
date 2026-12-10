#!/usr/bin/env python3
"""Herdr cross-agent read-only strategic advisor helper CLI.

Manages v2 per-harness advisor presets (~/.config/herdr-advisor/config.json),
enforces a per-terminal call cap, reuses a persistent read-only `hc` terminal,
and delegates discovery, capability validation, and CLI/hc builders to
herdr_delegate.py.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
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

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "herdr-advisor" / "config.json"
CONFIG_VERSION = hd.CONFIG_VERSION
VALID_AGENTS = ("claude", "agy", "opencode", "codex", "custom")
EFFORT_SUPPORT = hd.EFFORT_SUPPORT
VALID_EFFORTS = hd.VALID_EFFORTS
VALID_MODES = ("auto", "manual")
DEFAULT_MAX_CALLS = 3
MAX_BRIEF_LINES = 150
MAX_EVIDENCE_LINES = 100
MAX_TOTAL_LINES = 260
# Only agents whose CLI ends a turn with OSC 7501 may use `hc send --wait`; the rest
# (opencode, codex, custom) are sent without it and captured by polling. Codex OSC
# support is unverified, so polling it is harmless either way.
OSC_AGENTS = frozenset({"claude", "agy"})
POLL_INTERVAL_SECONDS = 3
READ_LINES = 200
TAIL_LINES = 40
VALID_STATUSES = ("reviewed", "declined")
VALID_VERDICTS = ("proceed", "revise", "escalate")
VALID_MARKS = ("consulted", "skipped", "conflict")
# Pairing ranks come from the model name only; families without evidence are
# unranked so no valid pair is refused. Order follows the plan-tasks spec.
MODEL_RANKS: tuple[tuple[str, str, int], ...] = (
    ("anthropic", "fable", 4),
    ("anthropic", "opus", 3),
    ("anthropic", "sonnet", 2),
    ("anthropic", "haiku", 1),
    ("agy", "neon", 3),
    ("agy", "argon", 2),
    ("agy", "hydrogen", 1),
)
OPENCODE_ADVISOR_AGENT = "herdr-advisor"
OPENCODE_ADVISOR_CONFIG: dict[str, Any] = {
    "agent": {
        OPENCODE_ADVISOR_AGENT: {
            "mode": "primary",
            "description": "read-only advisor",
            "permission": {
                "*": "deny",
                "read": {"*": "allow", "*.env": "deny", "*.env.*": "deny"},
                "grep": "allow",
                "glob": "allow",
                "list": "allow",
            },
        }
    }
}
ADVISOR_REPLY_FORMAT = (
    "Reply with a line containing only <<<ADVISOR {call}>>>, then at most 300 words, "
    "then `status: reviewed` or `status: declined` (declined = you lack context; name what "
    "is missing), then for reviewed `verdict: proceed|revise|escalate`, then a line "
    "containing only <<<END {call}>>>."
)
ADVISOR_SYSTEM_PROMPT = (
    "You are a senior read-only technical advisor. Never edit files or run destructive "
    "commands. Answer concisely (under 300 words): give concrete objections, root-cause "
    "hypotheses, edge cases, or a clear recommended decision citing path:line when relevant. "
    + ADVISOR_REPLY_FORMAT.format(call="<call>")
)
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
GLYPH_PREFIX_RE = re.compile(r"^[^A-Za-z0-9<]+")

find_binary = hd.find_binary
detect_harness = hd.detect_harness
_run_json_cmd = hd._run_json_cmd
build_hc_run_cmd = hd.build_hc_run_cmd
_sleep = time.sleep


def resolve_config_path(cli_config: str | None = None) -> Path:
    """Resolve advisor config path from CLI flag, env var, or default."""
    if cli_config:
        return Path(cli_config).expanduser()
    env_cfg = os.environ.get("HERDR_ADVISOR_CONFIG")
    if env_cfg:
        return Path(env_cfg).expanduser()
    return DEFAULT_CONFIG_PATH


def validate_config(data: Any) -> dict[str, Any]:
    """Validate and normalize a single harness advisor profile dictionary."""
    if not isinstance(data, dict):
        raise ValueError("config must be a JSON object")
    adv = data.get("advisor")
    if not isinstance(adv, dict):
        raise ValueError("advisor must be an object")
    agent = adv.get("agent")
    if agent not in VALID_AGENTS:
        raise ValueError(f"advisor.agent must be one of {VALID_AGENTS}, got {agent!r}")

    norm_adv: dict[str, Any] = {"agent": agent}
    model = adv.get("model")
    if model is not None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("advisor.model must be a non-empty string when provided")
        norm_adv["model"] = model.strip()
    if agent != "custom" and not norm_adv.get("model"):
        raise ValueError(f"advisor.model is required when agent is {agent!r}")

    cmd = adv.get("cmd")
    if agent == "custom":
        if not isinstance(cmd, list) or not cmd or not all(isinstance(s, str) and s.strip() for s in cmd):
            raise ValueError("advisor.cmd must be a non-empty list of strings when agent is 'custom'")
        norm_adv["cmd"] = [s.strip() for s in cmd]
    elif cmd is not None:
        raise ValueError("advisor.cmd is only valid when agent is 'custom'")

    allow_writable = adv.get("allow_writable")
    if allow_writable is not None:
        if not isinstance(allow_writable, bool):
            raise ValueError("advisor.allow_writable must be a boolean")
        if agent != "custom":
            raise ValueError("advisor.allow_writable is only valid when agent is 'custom'")
        norm_adv["allow_writable"] = allow_writable

    effort = adv.get("effort")
    if effort is not None:
        if effort not in VALID_EFFORTS:
            raise ValueError(f"advisor.effort must be one of {VALID_EFFORTS}, got {effort!r}")
        norm_adv["effort"] = effort

    on_machine = adv.get("on")
    if on_machine is not None:
        if not isinstance(on_machine, str) or not on_machine.strip():
            raise ValueError("advisor.on must be a non-empty string when provided")
        norm_adv["on"] = on_machine.strip()

    max_calls = data.get("max_calls", DEFAULT_MAX_CALLS)
    if isinstance(max_calls, bool) or not isinstance(max_calls, int) or not (1 <= max_calls <= 10):
        raise ValueError(f"max_calls must be an integer between 1 and 10, got {max_calls!r}")

    mode = data.get("mode", "auto")
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be one of {VALID_MODES}, got {mode!r}")

    return {"advisor": norm_adv, "max_calls": max_calls, "mode": mode}


def load_config_store(config_path: Path) -> dict[str, Any]:
    """Load v2 advisor config store, returning an empty store when missing or invalid."""
    return hd.load_v2_store(config_path, version=CONFIG_VERSION)


def load_config(config_path: Path, harness: str) -> dict[str, Any] | None:
    """Load saved advisor profile for a specific harness."""
    return hd.load_v2_profile(config_path, harness, version=CONFIG_VERSION)


def save_config(data: dict[str, Any], config_path: Path, harness: str) -> Path:
    """Validate and atomically save one harness's advisor profile in the v2 store."""
    normalized = validate_config(data)
    return hd.save_v2_profile(
        config_path,
        harness,
        normalized,
        tmp_prefix=".config-",
        version=CONFIG_VERSION,
    )


def validate_advisor_effort(
    agent: str, model: str | None, effort: str | None
) -> None:
    """Validate that an advisor effort/variant is supported by the target agent/model."""
    hd.validate_slots_capabilities(
        [("advisor", {"agent": agent, "model": model, "effort": effort})],
        harness=agent,
    )


def discover_env(
    config_path: Path, harness: str | None = None, *, include_models: bool | None = None
) -> dict[str, Any]:
    """Discover caller harness, installed advisor CLIs/models, machines, and profile."""
    current_harness = detect_harness(harness, find_binary("hc"))
    store = load_config_store(config_path)
    profile = store["profiles"].get(current_harness)
    if not isinstance(profile, dict):
        profile = None

    probe_models = (profile is None) if include_models is None else bool(include_models)
    caps = hd.discover_capabilities(harness=current_harness, include_models=probe_models)

    return {
        "config_path": str(config_path),
        "current_harness": current_harness,
        "all_harnesses": sorted(store["profiles"].keys()),
        "saved_config": profile,
        "models_probed": caps["models_probed"],
        "hc_available": caps["hc_available"],
        "hc_path": caps["hc_path"],
        "hc_terminal_id": caps["hc_terminal_id"],
        "hc_machines": caps["hc_machines"],
        "agents": caps["agents"],
    }


def build_advisor_argv(
    agent: str,
    model: str | None = None,
    effort: str | None = None,
    agent_bin: str | None = None,
    custom_cmd: list[str] | None = None,
    allow_writable: bool = False,
) -> list[str]:
    """Build strictly read-only interactive CLI argv for the advisor terminal."""
    if agent not in VALID_AGENTS:
        raise ValueError(f"unsupported advisor agent {agent!r}; expected one of {VALID_AGENTS}")
    if effort is not None and effort not in VALID_EFFORTS:
        raise ValueError(f"advisor effort must be one of {VALID_EFFORTS}, got {effort!r}")

    if agent == "custom":
        if not allow_writable:
            raise ValueError(
                "custom advisor cannot be verified read-only; set advisor.allow_writable=true "
                "or pass --allow-writable-advisor"
            )
        return hd.build_agent_argv("custom", custom_cmd=custom_cmd)[0]

    if agent == "agy":
        # Manual M1 failed: AGY plan mode ends in a plan-approval dialog and its
        # strict permissions block reads, so it cannot answer read-only. Fail closed.
        raise ValueError("agy advisor cannot be made read-only")

    if not isinstance(model, str) or not model.strip():
        raise ValueError("advisor model must be a non-empty string")
    clean_model = model.strip()
    resolved_bin = agent_bin or find_binary(agent) or agent

    if agent == "opencode":
        model_arg = (
            f"{clean_model}#{effort}" if (effort and "#" not in clean_model) else clean_model
        )
        return [
            "env",
            "OPENCODE_CONFIG_CONTENT="
            + json.dumps(OPENCODE_ADVISOR_CONFIG, separators=(",", ":")),
            resolved_bin,
            "mini",
            "--standalone",
            "--agent",
            OPENCODE_ADVISOR_AGENT,
            "-m",
            model_arg,
        ]

    argv, _ = hd.build_agent_argv(
        agent,
        model=clean_model,
        effort=effort,
        agent_bin=resolved_bin,
        prompt=None,
        read_only=True,
    )
    if agent == "claude":
        argv.extend(["--append-system-prompt", ADVISOR_SYSTEM_PROMPT])
    return argv


def default_state_dir() -> Path:
    """Return the durable state directory, honoring XDG_STATE_HOME."""
    xdg = os.environ.get("XDG_STATE_HOME", "").strip()
    if xdg:
        return Path(xdg).expanduser() / "herdr-advisor"
    return Path.home() / ".local" / "state" / "herdr-advisor"


def state_path_for(name: str, state_dir: Path | None = None) -> Path:
    """Return path to the per-terminal call counter state file."""
    base = state_dir or default_state_dir()
    return base / f"{name}.state.json"


def _load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"calls": 0}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"calls": 0}
    except (OSError, json.JSONDecodeError):
        return {"calls": 0}


def _save_state(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".state-", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
            fh.write("\n")
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _migrate_legacy_state(path: Path) -> None:
    """Move state from the pre-XDG temp location once, when the new path is missing."""
    if path.exists():
        return
    legacy = Path(tempfile.gettempdir()) / "herdr-advisor" / path.name
    if not legacy.is_file():
        return
    try:
        data = json.loads(legacy.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return
        _save_state(path, data)
    except (OSError, json.JSONDecodeError):
        return
    try:
        legacy.unlink()
    except OSError:
        pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def marks_path_for(name: str, state_dir: Path | None = None) -> Path:
    """Return path to the per-terminal marks file."""
    base = state_dir or default_state_dir()
    return base / name / "marks.jsonl"


def append_mark(
    state_dir: Path, name: str, kind: str, reason: str | None = None
) -> tuple[Path, int]:
    """Append one mark and return (marks path, number of recorded marks)."""
    if kind not in VALID_MARKS:
        raise ValueError(f"mark kind must be one of {VALID_MARKS}, got {kind!r}")
    path = marks_path_for(name, state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"kind": kind, "reason": reason, "at": _utc_now()}
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    os.chmod(path, 0o600)
    marks = sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    return path, marks


def check_brief(text: str, max_lines: int = MAX_BRIEF_LINES) -> str:
    """Validate that the consultation brief is non-empty and within the line cap."""
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("brief must not be empty")
    lines = cleaned.splitlines()
    if len(lines) > max_lines:
        raise ValueError(
            f"brief has {len(lines)} lines (max {max_lines}); distill to key path:line evidence first"
        )
    return cleaned


def build_payload(brief: str, evidence_files: list[str] | None = None) -> str:
    """Append the capped evidence pack after the brief, in the given order."""
    if not evidence_files:
        return brief
    lines = [brief, "", "## Evidence pack"]
    evidence_total = 0
    for raw_path in evidence_files:
        path = Path(raw_path).expanduser()
        try:
            content = path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise ValueError(f"cannot read evidence file {raw_path!r}: {exc}") from exc
        file_lines = content.splitlines()
        evidence_total += len(file_lines)
        if evidence_total > MAX_EVIDENCE_LINES:
            raise ValueError(
                f"evidence pack has {evidence_total} lines (max {MAX_EVIDENCE_LINES}); "
                "keep only the relevant hunks"
            )
        lines.append(f"### {path.name}")
        lines.extend(file_lines)
        lines.append("")
    payload = "\n".join(lines).strip()
    total = len(payload.splitlines())
    if total > MAX_TOTAL_LINES:
        raise ValueError(
            f"payload has {total} lines (max {MAX_TOTAL_LINES}); distill the brief or the evidence"
        )
    return payload


def model_rank(agent: str, model: str | None) -> tuple[str, int] | None:
    """Return (family, rank) for a known model name, else None (unranked)."""
    if not model:
        return None
    name = model.lower()
    for family, token, rank in MODEL_RANKS:
        if token in name:
            return family, rank
    return None


def _pairing_warning(
    advisor_agent: str, advisor_model: str | None, driver_model: str | None
) -> str | None:
    """Warn when the advisor ranks below the driver within the same family."""
    if not driver_model:
        return None
    advisor = model_rank(advisor_agent, advisor_model)
    driver = model_rank("", driver_model)
    if advisor is None or driver is None or advisor[0] != driver[0]:
        return None
    if advisor[1] >= driver[1]:
        return None
    return (
        f"advisor {advisor_model} (rank {advisor[1]}) is weaker than driver "
        f"{driver_model} (rank {driver[1]}) in family {advisor[0]}; pass "
        "--allow-weaker to silence"
    )


def _driver_model(args: argparse.Namespace) -> str | None:
    """Resolve the driver model from --driver-model or HERDR_ADVISOR_DRIVER_MODEL."""
    cli_value = (getattr(args, "driver_model", None) or "").strip()
    env_value = (os.environ.get("HERDR_ADVISOR_DRIVER_MODEL") or "").strip()
    return cli_value or env_value or None


def wrap_brief(brief: str, call_num: int, max_calls: int, advisor_agent: str) -> str:
    """Wrap the brief with the reply sentinel and a short read-only reminder."""
    header = (
        f"[Advisor consultation {call_num}/{max_calls} ({advisor_agent}) — read-only, "
        "<=300 words, cite path:line if relevant. "
        + ADVISOR_REPLY_FORMAT.format(call=call_num)
        + "]"
    )
    return f"{header}\n\n{brief}"


def _screen_lines(screen: str) -> list[str]:
    return ANSI_RE.sub("", screen).splitlines()


def _line_key(line: str) -> str:
    """Drop ANSI leftovers and a leading TUI glyph run before comparing a marker."""
    return GLYPH_PREFIX_RE.sub("", line).strip()


def _nonblank_tail(lines: list[str], limit: int = TAIL_LINES) -> str:
    kept = [line.rstrip() for line in lines if line.strip()]
    return "\n".join(kept[-limit:])


def _find_advice_block(lines: list[str], call: int) -> tuple[int, int] | None:
    """Return (start, end) of the last closed block for this call, or None."""
    start_marker = f"<<<ADVISOR {call}>>>"
    end_marker = f"<<<END {call}>>>"
    start = None
    for idx, line in enumerate(lines):
        if _line_key(line) == start_marker:
            start = idx
    if start is None:
        return None
    for idx in range(start + 1, len(lines)):
        if _line_key(lines[idx]) == end_marker:
            return start, idx
    return None


def extract_advice(screen: str, call: int) -> dict[str, Any]:
    """Extract the advisor's marked reply for one call from a terminal screen."""
    lines = _screen_lines(screen)
    unparsed: dict[str, Any] = {
        "status": "unparsed",
        "advice": _nonblank_tail(lines),
        "verdict": None,
    }
    block = _find_advice_block(lines, call)
    if block is None:
        return unparsed
    start, end = block
    body: list[str] = []
    status: str | None = None
    verdict: str | None = None
    for line in lines[start + 1 : end]:
        key = _line_key(line).lower()
        if key.startswith("status:"):
            status = key.split(":", 1)[1].strip()
            continue
        if key.startswith("verdict:"):
            verdict = key.split(":", 1)[1].strip()
            continue
        body.append(line.rstrip())
    if status not in VALID_STATUSES:
        return unparsed
    advice = "\n".join(body).strip()
    if status == "declined":
        return {"status": "declined", "advice": advice, "verdict": None}
    if verdict not in VALID_VERDICTS:
        return unparsed
    return {"status": "reviewed", "advice": advice, "verdict": verdict}


def _unparsed_reason(parsed: dict[str, Any], screen: str, call: int) -> str | None:
    """Explain an unparsed result: a closed block with a bad status, or a timeout."""
    if parsed.get("status") != "unparsed":
        return None
    if _find_advice_block(_screen_lines(screen), call) is not None:
        return "bad_status"
    return "timeout"


def _poll_advice(
    hc_bin: str, address: str, call: int, timeout: int
) -> tuple[dict[str, Any], str]:
    """Poll the screen until the marked block for this call appears or time runs out."""
    attempts = max(1, math.ceil(timeout / POLL_INTERVAL_SECONDS))
    parsed: dict[str, Any] = extract_advice("", call)
    screen = ""
    for attempt in range(attempts):
        _, _, screen, _ = _run_json_cmd(
            [hc_bin, "read", "--lines", str(READ_LINES), address], timeout=15
        )
        parsed = extract_advice(screen, call)
        if parsed["status"] != "unparsed":
            return parsed, screen
        if attempt + 1 < attempts:
            _sleep(POLL_INTERVAL_SECONDS)
    return parsed, screen


def _terminal_alive(hc_bin: str, address: str) -> bool:
    code, info, _, _ = _run_json_cmd([hc_bin, "get", "--json", address], timeout=10)
    return code == 0 and isinstance(info, dict) and info.get("state") == "live"


def _write_call_file(
    state_dir: Path, name: str, call: int, parsed: dict[str, Any], reason: str | None
) -> Path:
    """Write <state_dir>/<name>/calls/<call>.md (mode 0600) with the outcome."""
    calls_dir = state_dir / name / "calls"
    calls_dir.mkdir(parents=True, exist_ok=True)
    path = calls_dir / f"{call}.md"
    verdict = parsed.get("verdict") or "none"
    lines = [f"status: {parsed.get('status', 'unparsed')} verdict: {verdict}"]
    if reason:
        lines.append(f"reason: {reason}")
    advice = str(parsed.get("advice") or "")
    if advice:
        lines.extend(["", advice])
    content = "\n".join(lines).rstrip("\n") + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".call-", suffix=".tmp", dir=str(calls_dir))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return path


def _read_brief_arg(args: argparse.Namespace) -> str:
    if args.brief and args.brief_file:
        raise ValueError("pass either --brief or --brief-file, not both")
    if args.brief_file:
        raw = Path(args.brief_file).read_text(encoding="utf-8")
    elif args.brief:
        raw = args.brief
    else:
        raise ValueError("one of --brief or --brief-file is required")
    return build_payload(check_brief(raw), getattr(args, "evidence", None) or [])


def _resolve_advisor_settings(
    args: argparse.Namespace, config_path: Path, harness: str
) -> dict[str, Any]:
    saved = load_config(config_path, harness)
    adv = (saved or {}).get("advisor", {})
    agent = args.agent or adv.get("agent")
    model = args.model or adv.get("model")
    effort = args.effort or adv.get("effort")
    custom_cmd = hd._parse_custom_cmd(args.custom_cmd) or adv.get("cmd")
    on_machine = args.on or adv.get("on")
    max_calls = int((saved or {}).get("max_calls", DEFAULT_MAX_CALLS))
    allow_writable = bool(adv.get("allow_writable", False)) or bool(
        getattr(args, "allow_writable_advisor", False)
    )
    if not agent:
        raise ValueError(
            f"advisor agent missing for harness {harness!r}; save config at {config_path} or pass --agent"
        )
    if agent != "custom" and not model:
        raise ValueError(
            f"advisor model missing for {agent!r} (harness {harness!r}); save config at {config_path} or pass --model"
        )
    return {
        "harness": harness,
        "agent": agent,
        "model": model,
        "effort": effort,
        "custom_cmd": custom_cmd,
        "on": on_machine,
        "max_calls": max_calls,
        "allow_writable": allow_writable,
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
        harness = detect_harness(args.harness, find_binary("hc"))
        data = json.loads(raw)
        normalized = validate_config(data)
        adv = normalized["advisor"]
        validate_advisor_effort(adv["agent"], adv.get("model"), adv.get("effort"))
        saved_path = save_config(normalized, cfg, harness=harness)
    except (json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    out: dict[str, Any] = {
        "saved": str(saved_path),
        "harness": harness,
        "config": load_config(saved_path, harness),
    }
    driver_model = _driver_model(args)
    if driver_model:
        warning = _pairing_warning(adv["agent"], adv.get("model"), driver_model)
        out["warnings"] = [warning] if warning else []
    else:
        out["recommend"] = "pick an advisor stronger than your driver"
    print(json.dumps(out, indent=2))
    return 0


def _unavailable() -> dict[str, Any]:
    return {"status": "unavailable", "advice": "", "verdict": None}


def _result_payload(
    *,
    target: str,
    harness: str,
    address: str,
    agent: str,
    model: str | None,
    effort: str | None,
    on_machine: str | None,
    read_only: bool,
    call_num: int,
    max_calls: int,
    forced: bool,
    reused: bool,
    warnings: list[str],
    parsed: dict[str, Any],
    reason: str | None,
    screen: str,
    cmd: list[str],
    advice_path: Path | None,
) -> dict[str, Any]:
    return {
        "terminal": target,
        "harness": harness,
        "address": address,
        "agent": agent,
        "model": model,
        "effort": effort,
        "on": on_machine,
        "read_only": read_only,
        "call": call_num,
        "max_calls": max_calls,
        "forced": forced,
        "warnings": list(warnings),
        "reused": reused,
        "status": parsed.get("status"),
        "verdict": parsed.get("verdict"),
        "advice": parsed.get("advice") or "",
        "advice_path": str(advice_path) if advice_path else None,
        "reason": reason,
        "screen_tail": _nonblank_tail(_screen_lines(screen)),
        "cmd": cmd,
    }


def cmd_consult(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    state_dir = Path(args.state_dir).expanduser() if args.state_dir else default_state_dir()
    st_path = state_path_for(args.name, state_dir=state_dir)
    _migrate_legacy_state(st_path)
    state = _load_state(st_path)
    prev_calls = int(state.get("calls", 0))
    raw_attempts = state.get("attempts")
    attempts = (
        [a for a in raw_attempts if isinstance(a, dict)]
        if isinstance(raw_attempts, list)
        else []
    )
    pending = state.get("pending") if isinstance(state.get("pending"), dict) else None

    try:
        hc_bin = find_binary("hc")
        harness = detect_harness(args.harness, hc_bin)
        resolved = _resolve_advisor_settings(args, cfg, harness)
        agent = resolved["agent"]
        model = resolved["model"]
        effort = resolved["effort"]
        custom_cmd = resolved["custom_cmd"]
        on_machine = resolved["on"]
        max_calls = resolved["max_calls"]
        allow_writable = resolved["allow_writable"]
        read_only = agent != "custom"
        target = f"{on_machine}/{args.name}" if on_machine else args.name
        warnings: list[str] = []
        pairing = _pairing_warning(agent, model, _driver_model(args))
        if pairing is not None and not args.allow_weaker:
            warnings.append(pairing)

        validate_advisor_effort(agent, model, effort)
        if pending is not None and not args.dry_run:
            brief = ""
        else:
            brief = _read_brief_arg(args)
        hc_cmd_bin = hc_bin or "hc"
        agent_bin = None if (args.dry_run or agent == "custom") else find_binary(agent)
        if not args.dry_run and not hc_bin:
            raise ValueError("hc binary not found")
        if not args.dry_run and agent != "custom" and not agent_bin:
            raise ValueError(f"advisor binary {agent!r} not found")
        advisor_argv = build_advisor_argv(
            agent=agent,
            model=model,
            effort=effort,
            agent_bin=agent_bin,
            custom_cmd=custom_cmd,
            allow_writable=allow_writable,
        )
        labels = {"herdr-advisor.agent": agent, "herdr-advisor.harness": harness}
        if model:
            labels["herdr-advisor.model"] = model
        hc_cmd = build_hc_run_cmd(
            hc_bin=hc_cmd_bin,
            name=args.name,
            cwd=args.cwd,
            agent_argv=advisor_argv,
            labels=labels,
            on_machine=on_machine,
            no_parent=args.no_parent,
        )
    except (ValueError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    forced = bool(args.force_over_cap) and prev_calls >= max_calls

    if args.dry_run:
        pending_call = pending.get("call") if pending else None
        call_num = (
            int(pending_call) if isinstance(pending_call, int) else prev_calls + 1
        )
        if pending is None and prev_calls >= max_calls and not args.force_over_cap:
            print(
                json.dumps(
                    {
                        "error": "call cap reached",
                        "calls": prev_calls,
                        "max_calls": max_calls,
                        "hint": "Ask the user before passing --force-over-cap",
                    }
                ),
                file=sys.stderr,
            )
            return 3
        out = {
            "terminal": target,
            "harness": harness,
            "agent": agent,
            "model": model,
            "effort": effort,
            "on": on_machine,
            "read_only": read_only,
            "call": call_num,
            "max_calls": max_calls,
            "forced": forced,
            "warnings": warnings,
            "cmd": hc_cmd,
            "wrapped_brief": wrap_brief(brief, call_num, max_calls, agent),
        }
        print(json.dumps(out, indent=2))
        return 0

    if pending is not None:
        pending_call_raw = pending.get("call")
        pending_call = (
            int(pending_call_raw) if isinstance(pending_call_raw, int) else prev_calls
        )
        pending_addr = str(pending.get("address") or state.get("address") or target)
        reason: str | None = None
        if not _terminal_alive(hc_cmd_bin, pending_addr):
            state["pending"] = None
            _save_state(st_path, state)
            parsed = _unavailable()
            reason = "terminal not live"
            screen = ""
        else:
            parsed, screen = _poll_advice(
                hc_cmd_bin, pending_addr, pending_call, args.wait_timeout
            )
            reason = _unparsed_reason(parsed, screen, pending_call)
            if parsed["status"] in VALID_STATUSES or reason == "bad_status":
                state["pending"] = None
                _save_state(st_path, state)
        advice_path = _write_call_file(
            state_dir, args.name, pending_call, parsed, reason
        )
        print(
            json.dumps(
                _result_payload(
                    target=target,
                    harness=harness,
                    address=pending_addr,
                    agent=agent,
                    model=model,
                    effort=effort,
                    on_machine=on_machine,
                    read_only=read_only,
                    call_num=pending_call,
                    max_calls=max_calls,
                    forced=False,
                    reused=True,
                    warnings=warnings,
                    parsed=parsed,
                    reason=reason,
                    screen=screen,
                    cmd=hc_cmd,
                    advice_path=advice_path,
                ),
                indent=2,
            )
        )
        return 0

    if prev_calls >= max_calls and not args.force_over_cap:
        print(
            json.dumps(
                {
                    "error": "call cap reached",
                    "calls": prev_calls,
                    "max_calls": max_calls,
                    "hint": "Ask the user before passing --force-over-cap",
                }
            ),
            file=sys.stderr,
        )
        return 3

    call_num = prev_calls + 1
    wrapped = wrap_brief(brief, call_num, max_calls, agent)

    g_code, g_json, _, _ = _run_json_cmd([hc_cmd_bin, "get", "--json", target], timeout=10)
    reused = g_code == 0 and (g_json or {}).get("state") == "live"
    address = (g_json or {}).get("address") if reused else None
    screen = ""

    if not reused:
        r_code, r_json, _, _ = _run_json_cmd(hc_cmd, timeout=60)
        if r_code != 0:
            print(
                json.dumps(
                    _result_payload(
                        target=target,
                        harness=harness,
                        address=target,
                        agent=agent,
                        model=model,
                        effort=effort,
                        on_machine=on_machine,
                        read_only=read_only,
                        call_num=call_num,
                        max_calls=max_calls,
                        forced=forced,
                        reused=False,
                        warnings=warnings,
                        parsed=_unavailable(),
                        reason="hc run failed",
                        screen="",
                        cmd=hc_cmd,
                        advice_path=None,
                    ),
                    indent=2,
                )
            )
            return 0
        address = (r_json or {}).get("address") or target
        w_code, _, _, _ = _run_json_cmd(
            [hc_cmd_bin, "wait", "--json", "--timeout", str(args.ready_timeout), address],
            timeout=args.ready_timeout + 15,
        )
        if w_code != 0:
            _, _, scr_out, _ = _run_json_cmd(
                [hc_cmd_bin, "read", "--lines", "40", address], timeout=10
            )
            print(
                json.dumps(
                    _result_payload(
                        target=target,
                        harness=harness,
                        address=address,
                        agent=agent,
                        model=model,
                        effort=effort,
                        on_machine=on_machine,
                        read_only=read_only,
                        call_num=call_num,
                        max_calls=max_calls,
                        forced=forced,
                        reused=False,
                        warnings=warnings,
                        parsed=_unavailable(),
                        reason="readiness wait failed",
                        screen=scr_out,
                        cmd=hc_cmd,
                        advice_path=None,
                    ),
                    indent=2,
                )
            )
            return 0

    send_target = address or target
    state["calls"] = call_num
    state["attempts"] = attempts + [{"call": call_num, "forced": forced}]
    state["pending"] = {
        "call": call_num,
        "address": send_target,
        "sent_at": _utc_now(),
    }
    state["address"] = send_target
    state["agent"] = agent
    state["model"] = model
    _save_state(st_path, state)

    wait_for_turn = agent in OSC_AGENTS and not args.no_wait
    send_cmd = [hc_cmd_bin, "send", "--json"]
    if wait_for_turn:
        send_cmd.extend(["--wait", "--timeout", str(args.wait_timeout)])
    send_cmd.extend([send_target, wrapped])
    send_timeout = (args.wait_timeout + 65) if wait_for_turn else 75

    s_code, _s_json, _s_out, _s_err = _run_json_cmd(send_cmd, timeout=send_timeout)
    if s_code != 0:
        state["pending"] = None
        _save_state(st_path, state)
        parsed = _unavailable()
        reason = "send failed"
        _, _, screen, _ = _run_json_cmd(
            [hc_cmd_bin, "read", "--lines", "40", send_target], timeout=10
        )
        advice_path = _write_call_file(state_dir, args.name, call_num, parsed, reason)
        print(
            json.dumps(
                _result_payload(
                    target=target,
                    harness=harness,
                    address=send_target,
                    agent=agent,
                    model=model,
                    effort=effort,
                    on_machine=on_machine,
                    read_only=read_only,
                    call_num=call_num,
                    max_calls=max_calls,
                    forced=forced,
                    reused=reused,
                    warnings=warnings,
                    parsed=parsed,
                    reason=reason,
                    screen=screen,
                    cmd=hc_cmd,
                    advice_path=advice_path,
                ),
                indent=2,
            )
        )
        return 0

    try:
        append_mark(state_dir, args.name, "consulted")
    except OSError:
        pass

    if args.no_wait:
        parsed = {"status": "unparsed", "advice": "", "verdict": None}
        reason = "no_wait"
        screen = ""
    else:
        parsed, screen = _poll_advice(
            hc_cmd_bin, send_target, call_num, args.wait_timeout
        )
        reason = _unparsed_reason(parsed, screen, call_num)
        if parsed["status"] in VALID_STATUSES or reason == "bad_status":
            state["pending"] = None
            _save_state(st_path, state)

    advice_path = _write_call_file(state_dir, args.name, call_num, parsed, reason)
    print(
        json.dumps(
            _result_payload(
                target=target,
                harness=harness,
                address=send_target,
                agent=agent,
                model=model,
                effort=effort,
                on_machine=on_machine,
                read_only=read_only,
                call_num=call_num,
                max_calls=max_calls,
                forced=forced,
                reused=reused,
                warnings=warnings,
                parsed=parsed,
                reason=reason,
                screen=screen,
                cmd=hc_cmd,
                advice_path=advice_path,
            ),
            indent=2,
        )
    )
    return 0


def cmd_close(args: argparse.Namespace) -> int:
    hc_bin = find_binary("hc")
    target = f"{args.on}/{args.name}" if args.on else args.name
    state_dir = Path(args.state_dir).expanduser() if args.state_dir else default_state_dir()
    st_path = state_path_for(args.name, state_dir=state_dir)
    _migrate_legacy_state(st_path)

    terminal_existed = False
    if hc_bin:
        try:
            k_code, _, _, _ = _run_json_cmd([hc_bin, "kill", target], timeout=15)
            terminal_existed = k_code == 0
        except (OSError, subprocess.SubprocessError):
            pass
        try:
            _run_json_cmd([hc_bin, "rm", target], timeout=15)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        st_path.unlink()
    except OSError:
        pass
    if getattr(args, "purge", False):
        shutil.rmtree(state_dir / args.name, ignore_errors=True)
    print(
        json.dumps(
            {
                "closed": target,
                "terminal_existed": terminal_existed,
                "state_removed": not st_path.exists(),
            },
            indent=2,
        )
    )
    return 0


def cmd_mark(args: argparse.Namespace) -> int:
    """Record a consulted/skipped/conflict decision for one advisor name."""
    state_dir = Path(args.state_dir).expanduser() if args.state_dir else default_state_dir()
    if args.consulted:
        kind, reason = "consulted", None
    elif args.skipped is not None:
        kind, reason = "skipped", args.skipped.strip()
    elif args.conflict is not None:
        kind, reason = "conflict", args.conflict.strip()
    else:
        print(
            json.dumps(
                {"error": "pass one of --consulted, --skipped REASON, --conflict REASON"}
            ),
            file=sys.stderr,
        )
        return 2
    if kind != "consulted" and not reason:
        print(
            json.dumps({"error": f"--{kind} requires a non-empty reason"}),
            file=sys.stderr,
        )
        return 2
    try:
        path, marks = append_mark(state_dir, args.name, kind, reason or None)
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(
        json.dumps(
            {
                "name": args.name,
                "kind": kind,
                "reason": reason or None,
                "marks_path": str(path),
                "marks": marks,
            },
            indent=2,
        )
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for herdr_advisor."""
    parser = argparse.ArgumentParser(description="Herdr cross-agent advisor helper")
    parser.add_argument("--config", help="Override config.json path")
    parser.add_argument("--harness", help="Override caller harness profile name (agy|claude|opencode|codex|default)")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_disc = sub.add_parser("discover", help="Discover caller harness, advisor CLIs, models, hc and preset")
    disc_grp = p_disc.add_mutually_exclusive_group()
    disc_grp.add_argument("--with-models", action="store_true", help="Probe live model and machine lists")
    disc_grp.add_argument("--no-models", action="store_true", help="Skip live model and machine probes")
    p_disc.set_defaults(func=cmd_discover)

    p_save = sub.add_parser("save-config", help="Validate and save advisor profile for the active harness")
    p_save.add_argument("json_input", help="JSON string or '-' for stdin")
    p_save.add_argument("--driver-model", help="Driver model used to warn about a weaker advisor")
    p_save.set_defaults(func=cmd_save_config)

    p_consult = sub.add_parser("consult", help="Consult the persistent read-only advisor via hc")
    p_consult.add_argument("--name", default="advisor", help="Unique hc terminal name (default: advisor)")
    p_consult.add_argument("--cwd", default=".", help="Working directory")
    p_consult.add_argument("--agent", help="Override advisor agent (claude|agy|opencode|codex|custom)")
    p_consult.add_argument("--model", help="Override advisor model")
    p_consult.add_argument("--effort", help="Override advisor effort (none|low|medium|high|xhigh|max)")
    p_consult.add_argument("--custom-cmd", help="JSON array command when --agent custom")
    p_consult.add_argument("--brief", help="Consultation brief text")
    p_consult.add_argument("--brief-file", help="Path to brief file")
    p_consult.add_argument(
        "--evidence",
        action="append",
        default=[],
        help="Append an evidence file under '## Evidence pack' (repeatable)",
    )
    p_consult.add_argument("--driver-model", help="Driver model for the pairing guard warning")
    p_consult.add_argument(
        "--allow-weaker",
        action="store_true",
        help="Suppress the warning when the advisor is weaker than the driver",
    )
    p_consult.add_argument("--state-dir", help="Override state directory for call counter")
    p_consult.add_argument("--on", help="Remote hc machine name")
    p_consult.add_argument("--no-parent", action="store_true", help="Pass --no-parent to hc run")
    p_consult.add_argument("--wait-timeout", type=int, default=180, help="Turn completion timeout in seconds")
    p_consult.add_argument("--ready-timeout", type=int, default=45, help="Initial readiness timeout in seconds")
    p_consult.add_argument("--no-wait", action="store_true", help="Send without waiting for turn completion")
    p_consult.add_argument("--force-over-cap", action="store_true", help="Allow exceeding max_calls")
    p_consult.add_argument(
        "--allow-writable-advisor",
        action="store_true",
        help="Allow a custom advisor that cannot be verified read-only",
    )
    p_consult.add_argument("--dry-run", action="store_true", help="Print planned command without launching")
    p_consult.set_defaults(func=cmd_consult)

    p_close = sub.add_parser("close", help="Kill/remove the advisor terminal and clear state")
    p_close.add_argument("--name", default="advisor", help="Advisor terminal name (default: advisor)")
    p_close.add_argument("--on", help="Remote hc machine name")
    p_close.add_argument("--state-dir", help="Override state directory")
    p_close.add_argument(
        "--purge",
        action="store_true",
        help="Also remove saved call files and marks for this advisor",
    )
    p_close.set_defaults(func=cmd_close)

    p_mark = sub.add_parser("mark", help="Record a consulted/skipped/conflict advisor decision")
    p_mark.add_argument("--name", required=True, help="Advisor terminal name")
    p_mark.add_argument("--state-dir", help="Override state directory")
    mark_grp = p_mark.add_mutually_exclusive_group()
    mark_grp.add_argument("--consulted", action="store_true", help="Record that the advisor was consulted")
    mark_grp.add_argument("--skipped", metavar="REASON", help="Record a skipped consult with a reason")
    mark_grp.add_argument("--conflict", metavar="REASON", help="Record advice that contradicts the evidence")
    p_mark.set_defaults(func=cmd_mark)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
