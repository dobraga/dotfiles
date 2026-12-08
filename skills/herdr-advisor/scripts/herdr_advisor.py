#!/usr/bin/env python3
"""Herdr cross-agent read-only strategic advisor helper CLI.

Discovers caller harness, available advisor CLIs/models/machines, manages v2
per-harness advisor presets, launches/reuses a persistent read-only `hc`
terminal with a call cap, and captures the advisor's response.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "herdr-advisor" / "config.json"
CONFIG_VERSION = 2
VALID_AGENTS = ("claude", "agy", "opencode", "codex", "custom")
VALID_EFFORTS = ("low", "medium", "high", "xhigh")
VALID_MODES = ("auto", "manual")
DEFAULT_MAX_CALLS = 3
MAX_BRIEF_LINES = 180
HARNESS_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
HC_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
FALLBACK_BIN_DIRS = (
    Path.home() / ".opencode" / "bin",
    Path.home() / ".local" / "bin",
    Path("/opt/homebrew/bin"),
    Path("/usr/local/bin"),
)
ADVISOR_SYSTEM_PROMPT = (
    "You are a senior read-only technical advisor. Never edit files or run destructive "
    "commands. Answer concisely (under 300 words): give concrete objections, root-cause "
    "hypotheses, edge cases, or a clear recommended decision citing path:line when relevant. "
    "End with 'verdict: proceed | revise | escalate'."
)


def resolve_config_path(cli_config: str | None = None) -> Path:
    """Resolve advisor config path from CLI flag, env var, or default."""
    if cli_config:
        return Path(cli_config).expanduser()
    env_cfg = os.environ.get("HERDR_ADVISOR_CONFIG")
    if env_cfg:
        return Path(env_cfg).expanduser()
    return DEFAULT_CONFIG_PATH


def find_binary(name: str) -> str | None:
    """Locate an executable on PATH or standard fallback directories."""
    found = shutil.which(name)
    if found:
        return found
    for d in FALLBACK_BIN_DIRS:
        candidate = d / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def _run_text(cmd: list[str], timeout: int = 10) -> tuple[int, str]:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return res.returncode, res.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def _normalize_harness(name: str) -> str:
    cleaned = name.strip().lower()
    if not HARNESS_NAME_RE.match(cleaned):
        raise ValueError(f"invalid harness name {name!r}: must match {HARNESS_NAME_RE.pattern}")
    return cleaned


def _harness_from_app(app_name: str | None) -> str | None:
    if not app_name:
        return None
    low = app_name.strip().lower()
    if low in ("antigravity", "agy"):
        return "agy"
    if low in ("claude", "claude-code"):
        return "claude"
    if low == "opencode":
        return "opencode"
    if low == "codex":
        return "codex"
    return None


def detect_harness(cli_harness: str | None = None, hc_bin: str | None = None) -> str:
    """Detect the active caller harness from override, env vars, or hc metadata."""
    if cli_harness and cli_harness.strip():
        return _normalize_harness(cli_harness)
    env_harness = os.environ.get("HERDR_HARNESS")
    if env_harness and env_harness.strip():
        return _normalize_harness(env_harness)

    keys = os.environ.keys()
    if any(k.startswith("ANTIGRAVITY_") for k in keys):
        return "agy"
    if "CLAUDECODE" in os.environ or any(k.startswith("CLAUDE_CODE_") for k in keys):
        return "claude"
    if "OPENCODE" in os.environ or any(k.startswith("OPENCODE_") for k in keys):
        return "opencode"
    if any(k.startswith("CODEX_") for k in keys):
        return "codex"

    term_id = os.environ.get("HC_TERMINAL_ID")
    hc = hc_bin or find_binary("hc")
    if term_id and hc:
        code, out = _run_text([hc, "get", term_id, "--json"], timeout=5)
        if code == 0 and out.strip():
            try:
                info = json.loads(out)
                if isinstance(info, dict):
                    app = (info.get("status") or {}).get("app") or (info.get("foreground") or {}).get("name")
                    mapped = _harness_from_app(app)
                    if mapped:
                        return mapped
            except json.JSONDecodeError:
                pass
    return "default"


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
    empty = {"version": CONFIG_VERSION, "profiles": {}}
    if not config_path.is_file():
        return empty
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty
    if (
        not isinstance(data, dict)
        or data.get("version") != CONFIG_VERSION
        or not isinstance(data.get("profiles"), dict)
    ):
        return empty
    return {"version": CONFIG_VERSION, "profiles": dict(data["profiles"])}


def load_config(config_path: Path, harness: str) -> dict[str, Any] | None:
    """Load saved advisor profile for a specific harness."""
    profile = load_config_store(config_path)["profiles"].get(harness)
    return profile if isinstance(profile, dict) else None


def save_config(data: dict[str, Any], config_path: Path, harness: str) -> Path:
    """Validate and atomically save one harness's advisor profile in the v2 store."""
    norm_harness = _normalize_harness(harness)
    normalized = validate_config(data)
    store = load_config_store(config_path)
    store["profiles"][norm_harness] = normalized

    config_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".config-", suffix=".tmp", dir=str(config_path.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(store, fh, indent=2)
            fh.write("\n")
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, config_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return config_path


def list_agy_models(agy_bin: str) -> list[dict[str, str]]:
    """Run `agy models` and parse `<id>\\t<label>` lines."""
    code, out = _run_text([agy_bin, "models"], timeout=10)
    if code != 0:
        return []
    models: list[dict[str, str]] = []
    for line in out.splitlines():
        stripped = line.strip()
        if not stripped or stripped.lower().startswith("fetching"):
            continue
        if "\t" in stripped:
            mid, label = stripped.split("\t", 1)
            models.append({"id": mid.strip(), "label": label.strip()})
        else:
            token = stripped.split()[0]
            if "-" in token:
                models.append({"id": token, "label": token})
    return models


def list_opencode_models(oc_bin: str) -> list[str]:
    """Run `opencode models` and parse `provider/model` lines."""
    code, out = _run_text([oc_bin, "models"], timeout=10)
    if code != 0:
        return []
    models: list[str] = []
    for line in out.splitlines():
        token = line.strip().split()[0] if line.strip() else ""
        if token and "/" in token:
            models.append(token)
    return models


def _list_hc_machines(hc_bin: str) -> list[Any]:
    code, out = _run_text([hc_bin, "machine", "ls", "--json"], timeout=5)
    if code != 0 or not out.strip():
        return []
    try:
        parsed = json.loads(out)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict) and isinstance(parsed.get("machines"), list):
            return parsed["machines"]
    except json.JSONDecodeError:
        pass
    return []


def discover_env(config_path: Path, harness: str | None = None) -> dict[str, Any]:
    """Discover caller harness, installed advisor CLIs/models, machines, and profile."""
    hc_bin = find_binary("hc")
    claude_bin = find_binary("claude")
    agy_bin = find_binary("agy")
    oc_bin = find_binary("opencode")
    codex_bin = find_binary("codex")

    current_harness = detect_harness(harness, hc_bin)
    store = load_config_store(config_path)
    profile = store["profiles"].get(current_harness)
    if not isinstance(profile, dict):
        profile = None

    return {
        "config_path": str(config_path),
        "current_harness": current_harness,
        "all_harnesses": sorted(store["profiles"].keys()),
        "saved_config": profile,
        "hc_available": bool(hc_bin),
        "hc_path": hc_bin,
        "hc_terminal_id": os.environ.get("HC_TERMINAL_ID") or None,
        "hc_machines": _list_hc_machines(hc_bin) if hc_bin else [],
        "agents": {
            "claude": {"installed": bool(claude_bin), "path": claude_bin},
            "agy": {
                "installed": bool(agy_bin),
                "path": agy_bin,
                "models": list_agy_models(agy_bin) if agy_bin else [],
            },
            "opencode": {
                "installed": bool(oc_bin),
                "path": oc_bin,
                "models": list_opencode_models(oc_bin) if oc_bin else [],
            },
            "codex": {"installed": bool(codex_bin), "path": codex_bin},
        },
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

    if agent == "custom":
        if not custom_cmd or not all(isinstance(s, str) and s.strip() for s in custom_cmd):
            raise ValueError("custom advisor requires a non-empty command list")
        return list(custom_cmd)

    if not isinstance(model, str) or not model.strip():
        raise ValueError("advisor model must be a non-empty string")

    bin_path = agent_bin or find_binary(agent) or agent
    clean_model = model.strip()

    if agent == "claude":
        argv = [bin_path, "--model", clean_model]
        if effort:
            argv.extend(["--effort", effort])
        argv.extend(["--tools", "Read,Grep,Glob", "--append-system-prompt", ADVISOR_SYSTEM_PROMPT])
        return argv

    if agent == "agy":
        return [bin_path, "--model", clean_model, "--mode", "plan"]

    if agent == "codex":
        return [bin_path, "--no-daemon", "--model", clean_model, "--sandbox", "read-only"]

    # opencode
    return [bin_path, "mini", "-m", clean_model, "--agent", "plan"]


def build_hc_run_cmd(
    hc_bin: str,
    name: str,
    cwd: str,
    advisor_argv: list[str],
    labels: dict[str, str] | None = None,
    on_machine: str | None = None,
    no_parent: bool = False,
) -> list[str]:
    """Build an `hc run --bg --json` command launching the advisor terminal."""
    if not HC_NAME_RE.match(name):
        raise ValueError(
            f"invalid hc terminal name {name!r}: must be 1-32 chars of [a-z0-9_-], starting with [a-z0-9]"
        )
    cmd = [hc_bin, "run", "--bg", "--json", "--name", name, "--cwd", cwd]
    if on_machine:
        cmd.extend(["--on", on_machine])
    if no_parent:
        cmd.append("--no-parent")
    for k, v in (labels or {}).items():
        cmd.extend(["--label", f"{k}={v}"])
    cmd.append("--")
    cmd.extend(advisor_argv)
    return cmd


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


def _parse_custom_cmd(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"--custom-cmd must be a JSON array: {exc}") from exc
    if not isinstance(parsed, list) or not parsed or not all(isinstance(s, str) and s.strip() for s in parsed):
        raise ValueError("--custom-cmd must be a non-empty JSON array of strings")
    return [s.strip() for s in parsed]


def _resolve_advisor_settings(
    args: argparse.Namespace, config_path: Path, harness: str
) -> dict[str, Any]:
    saved = load_config(config_path, harness)
    adv = (saved or {}).get("advisor", {})
    agent = args.agent or adv.get("agent")
    model = args.model or adv.get("model")
    effort = args.effort or adv.get("effort")
    custom_cmd = _parse_custom_cmd(args.custom_cmd) or adv.get("cmd")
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


def _run_json_cmd(cmd: list[str], timeout: int = 60) -> tuple[int, dict[str, Any] | None, str, str]:
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    parsed: dict[str, Any] | None = None
    if res.stdout.strip():
        try:
            obj = json.loads(res.stdout)
            if isinstance(obj, dict):
                parsed = obj
        except json.JSONDecodeError:
            parsed = None
    return res.returncode, parsed, res.stdout, res.stderr


def cmd_discover(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    try:
        info = discover_env(cfg, harness=args.harness)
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
        saved_path = save_config(data, cfg, harness=harness)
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
            advisor_argv=advisor_argv,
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
    p_disc.set_defaults(func=cmd_discover)

    p_save = sub.add_parser("save-config", help="Validate and save advisor profile for the active harness")
    p_save.add_argument("json_input", help="JSON string or '-' for stdin")
    p_save.set_defaults(func=cmd_save_config)

    p_consult = sub.add_parser("consult", help="Consult the persistent read-only advisor via hc")
    p_consult.add_argument("--name", default="advisor", help="Unique hc terminal name (default: advisor)")
    p_consult.add_argument("--cwd", default=".", help="Working directory")
    p_consult.add_argument("--agent", help="Override advisor agent (claude|agy|opencode|codex|custom)")
    p_consult.add_argument("--model", help="Override advisor model")
    p_consult.add_argument("--effort", help="Override advisor effort (low|medium|high|xhigh)")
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
