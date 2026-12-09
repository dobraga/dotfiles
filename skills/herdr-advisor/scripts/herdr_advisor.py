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
import os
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

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "herdr-advisor" / "config.json"
CONFIG_VERSION = hd.CONFIG_VERSION
VALID_AGENTS = ("claude", "agy", "opencode", "codex", "custom")
EFFORT_SUPPORT = hd.EFFORT_SUPPORT
VALID_EFFORTS = hd.VALID_EFFORTS
VALID_MODES = ("auto", "manual")
DEFAULT_MAX_CALLS = 3
MAX_BRIEF_LINES = 180
ADVISOR_SYSTEM_PROMPT = (
    "You are a senior read-only technical advisor. Never edit files or run destructive "
    "commands. Answer concisely (under 300 words): give concrete objections, root-cause "
    "hypotheses, edge cases, or a clear recommended decision citing path:line when relevant. "
    "End with 'verdict: proceed | revise | escalate'."
)

find_binary = hd.find_binary
detect_harness = hd.detect_harness
_run_json_cmd = hd._run_json_cmd
build_hc_run_cmd = hd.build_hc_run_cmd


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
) -> list[str]:
    """Build strictly read-only interactive CLI argv for the advisor terminal."""
    if agent not in VALID_AGENTS:
        raise ValueError(f"unsupported advisor agent {agent!r}; expected one of {VALID_AGENTS}")
    if effort is not None and effort not in VALID_EFFORTS:
        raise ValueError(f"advisor effort must be one of {VALID_EFFORTS}, got {effort!r}")

    clean_model: str | None = None
    if agent != "custom":
        if not isinstance(model, str) or not model.strip():
            raise ValueError("advisor model must be a non-empty string")
        clean_model = model.strip()

    resolved_bin = None if agent == "custom" else (agent_bin or find_binary(agent) or agent)
    argv, _ = hd.build_agent_argv(
        agent,
        model=clean_model,
        effort=effort,
        agent_bin=resolved_bin,
        prompt=None,
        read_only=True,
        custom_cmd=custom_cmd,
    )
    if agent == "claude":
        argv.extend(["--append-system-prompt", ADVISOR_SYSTEM_PROMPT])
    return argv


def state_path_for(name: str, state_dir: Path | None = None) -> Path:
    """Return path to the per-terminal call counter state file."""
    base = state_dir or (Path(tempfile.gettempdir()) / "herdr-advisor")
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


def wrap_brief(brief: str, call_num: int, max_calls: int, advisor_agent: str) -> str:
    """Wrap the brief with a short read-only/format reminder."""
    header = (
        f"[Advisor consultation {call_num}/{max_calls} ({advisor_agent}) — "
        "read-only, <=300 words, cite path:line if relevant, end with 'verdict: proceed | revise | escalate']"
    )
    return f"{header}\n\n{brief}"


def _read_brief_arg(args: argparse.Namespace) -> str:
    if args.brief and args.brief_file:
        raise ValueError("pass either --brief or --brief-file, not both")
    if args.brief_file:
        raw = Path(args.brief_file).read_text(encoding="utf-8")
    elif args.brief:
        raw = args.brief
    else:
        raise ValueError("one of --brief or --brief-file is required")
    return check_brief(raw)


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
    print(
        json.dumps(
            {
                "saved": str(saved_path),
                "harness": harness,
                "config": load_config(saved_path, harness),
            },
            indent=2,
        )
    )
    return 0


def cmd_consult(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    state_dir = Path(args.state_dir) if args.state_dir else None
    st_path = state_path_for(args.name, state_dir=state_dir)
    state = _load_state(st_path)
    prev_calls = int(state.get("calls", 0))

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
        target = f"{on_machine}/{args.name}" if on_machine else args.name

        validate_advisor_effort(agent, model, effort)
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
    out_base: dict[str, Any] = {
        "terminal": target,
        "harness": harness,
        "agent": agent,
        "model": model,
        "effort": effort,
        "on": on_machine,
        "call": call_num,
        "max_calls": max_calls,
        "cmd": hc_cmd,
        "wrapped_brief": wrapped,
    }
    if args.dry_run:
        out_base["dry_run"] = True
        print(json.dumps(out_base, indent=2))
        return 0

    g_code, g_json, _, _ = _run_json_cmd([hc_cmd_bin, "get", "--json", target], timeout=10)
    reused = g_code == 0 and (g_json or {}).get("state") == "live"
    address = (g_json or {}).get("address") if reused else None

    if not reused:
        r_code, r_json, r_out, r_err = _run_json_cmd(hc_cmd, timeout=60)
        if r_code != 0:
            print(
                json.dumps(
                    {"error": "hc run failed", "code": r_code, "stderr": r_err.strip(), "stdout": r_out.strip()}
                ),
                file=sys.stderr,
            )
            return 1
        address = (r_json or {}).get("address") or target
        w_code, _, _, w_err = _run_json_cmd(
            [hc_cmd_bin, "wait", "--json", "--timeout", str(args.ready_timeout), address],
            timeout=args.ready_timeout + 15,
        )
        if w_code != 0:
            _, _, scr_out, _ = _run_json_cmd([hc_cmd_bin, "read", "--lines", "40", address], timeout=10)
            print(
                json.dumps(
                    {
                        "error": "advisor readiness wait failed",
                        "address": address,
                        "stderr": w_err.strip(),
                        "screen": scr_out,
                    }
                ),
                file=sys.stderr,
            )
            return 1

    send_target = address or target
    send_cmd = [hc_cmd_bin, "send", "--json"]
    if not args.no_wait:
        send_cmd.extend(["--wait", "--timeout", str(args.wait_timeout)])
    send_cmd.extend([send_target, wrapped])
    send_timeout = (args.wait_timeout + 65) if not args.no_wait else 75

    s_code, s_json, s_out, s_err = _run_json_cmd(send_cmd, timeout=send_timeout)
    if s_code != 0:
        _, _, scr_out, _ = _run_json_cmd([hc_cmd_bin, "read", "--lines", "40", send_target], timeout=10)
        print(
            json.dumps(
                {
                    "error": "hc send failed",
                    "address": send_target,
                    "code": s_code,
                    "stderr": s_err.strip(),
                    "stdout": s_out.strip(),
                    "screen": scr_out,
                }
            ),
            file=sys.stderr,
        )
        return 1

    _save_state(
        st_path,
        {"calls": call_num, "address": send_target, "agent": agent, "model": model},
    )

    resp: dict[str, Any] = {
        "terminal": target,
        "harness": harness,
        "address": send_target,
        "agent": agent,
        "model": model,
        "effort": effort,
        "on": on_machine,
        "call": call_num,
        "max_calls": max_calls,
        "reused": reused,
        "send": s_json,
    }
    if not args.no_wait:
        _, _, scr_out, _ = _run_json_cmd([hc_cmd_bin, "read", "--lines", "120", send_target], timeout=15)
        resp["screen"] = scr_out
    print(json.dumps(resp, indent=2))
    return 0


def cmd_close(args: argparse.Namespace) -> int:
    hc_bin = find_binary("hc") or "hc"
    target = f"{args.on}/{args.name}" if args.on else args.name
    state_dir = Path(args.state_dir) if args.state_dir else None
    st_path = state_path_for(args.name, state_dir=state_dir)

    if find_binary("hc"):
        _run_json_cmd([hc_bin, "kill", target], timeout=15)
        _run_json_cmd([hc_bin, "rm", target], timeout=15)
    st_path.unlink(missing_ok=True)
    print(json.dumps({"closed": target}, indent=2))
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
    p_consult.add_argument("--state-dir", help="Override state directory for call counter")
    p_consult.add_argument("--on", help="Remote hc machine name")
    p_consult.add_argument("--no-parent", action="store_true", help="Pass --no-parent to hc run")
    p_consult.add_argument("--wait-timeout", type=int, default=180, help="Turn completion timeout in seconds")
    p_consult.add_argument("--ready-timeout", type=int, default=45, help="Initial readiness timeout in seconds")
    p_consult.add_argument("--no-wait", action="store_true", help="Send without waiting for turn completion")
    p_consult.add_argument("--force-over-cap", action="store_true", help="Allow exceeding max_calls")
    p_consult.add_argument("--dry-run", action="store_true", help="Print planned command without launching")
    p_consult.set_defaults(func=cmd_consult)

    p_close = sub.add_parser("close", help="Kill/remove the advisor terminal and clear state")
    p_close.add_argument("--name", default="advisor", help="Advisor terminal name (default: advisor)")
    p_close.add_argument("--on", help="Remote hc machine name")
    p_close.add_argument("--state-dir", help="Override state directory")
    p_close.set_defaults(func=cmd_close)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
