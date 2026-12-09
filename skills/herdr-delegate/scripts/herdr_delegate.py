#!/usr/bin/env python3
"""Pure shared Herdr cross-agent delegation engine.

Provides harness/binary discovery, live model/effort capability probing and
validation, generic atomic v2 profile persistence, interactive `hc` worker
launches, reactive terminal collection, and orphan terminal cleanup.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

CONFIG_VERSION = 2
VALID_AGENTS = ("current", "opencode", "claude", "agy", "codex", "custom")
VALID_EFFORTS = ("none", "low", "medium", "high", "xhigh", "max")
EFFORT_REQUIRED_AGENTS = frozenset({"current", "claude", "codex"})
DISALLOWED_CURRENT_HARNESSES = frozenset({"agy"})
EFFORT_SUPPORT: dict[str, bool | str] = {
    "claude": True,
    "codex": True,
    "agy": True,
    "opencode": True,
}
DEFAULT_AGENT_EFFORTS: dict[str, tuple[str, ...]] = {
    "claude": ("low", "medium", "high", "xhigh", "max"),
    "agy": ("none", "low", "medium", "high", "xhigh", "max"),
    "codex": ("low", "medium", "high", "xhigh"),
}
VALID_ROLES = ("worker", "explorer", "planner")
HARNESS_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
HC_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
FALLBACK_BIN_DIRS = (
    Path.home() / ".opencode" / "bin",
    Path.home() / ".local" / "bin",
    Path("/opt/homebrew/bin"),
    Path("/usr/local/bin"),
)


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


def _run_json_cmd(
    cmd: list[str], timeout: int = 60
) -> tuple[int, dict[str, Any] | None, str, str]:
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
                    app = (info.get("status") or {}).get("app") or (
                        info.get("foreground") or {}
                    ).get("name")
                    mapped = _harness_from_app(app)
                    if mapped:
                        return mapped
            except json.JSONDecodeError:
                pass
    return "default"


def load_v2_store(config_path: Path, version: int = CONFIG_VERSION) -> dict[str, Any]:
    """Load a v2 per-harness JSON config store, ignoring missing or non-v2 files."""
    empty = {"version": version, "profiles": {}}
    if not config_path.is_file():
        return empty
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty
    if (
        not isinstance(data, dict)
        or data.get("version") != version
        or not isinstance(data.get("profiles"), dict)
    ):
        return empty
    return {"version": version, "profiles": dict(data["profiles"])}


def load_v2_profile(
    config_path: Path, harness: str, version: int = CONFIG_VERSION
) -> dict[str, Any] | None:
    """Load the saved profile for a specific harness from a v2 store."""
    profile = load_v2_store(config_path, version=version)["profiles"].get(harness)
    return profile if isinstance(profile, dict) else None


def save_v2_profile(
    config_path: Path,
    harness: str,
    normalized_profile: dict[str, Any],
    *,
    tmp_prefix: str = ".config-",
    version: int = CONFIG_VERSION,
) -> Path:
    """Atomically save a validated harness profile into a v2 config store (mode 0600)."""
    norm_harness = _normalize_harness(harness)
    store = load_v2_store(config_path, version=version)
    store["profiles"][norm_harness] = normalized_profile

    config_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=tmp_prefix, suffix=".tmp", dir=str(config_path.parent)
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


def _validate_slot(
    slot: Any, label: str, *, harness: str | None = None
) -> dict[str, Any]:
    if not isinstance(slot, dict):
        raise ValueError(f"{label} must be an object")
    agent = slot.get("agent")
    if agent not in VALID_AGENTS:
        raise ValueError(f"{label}.agent must be one of {VALID_AGENTS}, got {agent!r}")
    if harness in DISALLOWED_CURRENT_HARNESSES and agent == "current":
        raise ValueError(
            f"{label}.agent cannot be 'current' for harness {harness!r} "
            f"(native subagents ignore concrete model/effort); use agent={harness!r} instead"
        )
    out: dict[str, Any] = {"agent": agent}

    model = slot.get("model")
    if model is not None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError(f"{label}.model must be a non-empty string when provided")
        out["model"] = model.strip()
    if agent != "custom" and not out.get("model"):
        raise ValueError(f"{label}.model is required when agent is {agent!r}")

    effort = slot.get("effort")
    if effort is not None:
        if effort not in VALID_EFFORTS:
            raise ValueError(f"{label}.effort must be one of {VALID_EFFORTS}, got {effort!r}")
        out["effort"] = effort
    if agent in EFFORT_REQUIRED_AGENTS and "effort" not in out:
        raise ValueError(f"{label}.effort is required when agent is {agent!r}")

    cmd = slot.get("cmd")
    if agent == "custom":
        if not isinstance(cmd, list) or not cmd or not all(isinstance(s, str) and s.strip() for s in cmd):
            raise ValueError(f"{label}.cmd must be a non-empty list of strings when agent is 'custom'")
        out["cmd"] = [s.strip() for s in cmd]
    elif cmd is not None:
        raise ValueError(f"{label}.cmd is only valid when agent is 'custom'")

    on_machine = slot.get("on")
    if on_machine is not None:
        if not isinstance(on_machine, str) or not on_machine.strip():
            raise ValueError(f"{label}.on must be a non-empty string when provided")
        out["on"] = on_machine.strip()

    return out


def effort_is_applied(
    agent: str, effort: str | None, model: str | None = None
) -> bool:
    """Return True when the CLI actually applies an explicit effort/variant flag."""
    if agent == "opencode":
        return bool(effort) or bool(model and "#" in model)
    if agent in ("claude", "codex", "agy"):
        return bool(effort)
    return False


def _parse_efforts_from_help(text: str) -> list[str]:
    m = re.search(r"--effort\b[^\n]*(?:\n[^\n]*){0,2}\(([^)\n]+)\)", text)
    if not m:
        return []
    tokens = [tok.strip().lower() for tok in re.split(r"[|,\s]+", m.group(1)) if tok.strip()]
    out: list[str] = []
    for tok in tokens:
        if tok in VALID_EFFORTS and tok not in out:
            out.append(tok)
    return out


def _probe_cli_efforts(agent: str, bin_path: str | None) -> list[str]:
    if bin_path:
        code, out = _run_text([bin_path, "--help"], timeout=10)
        if code == 0 and out:
            parsed = _parse_efforts_from_help(out)
            if parsed:
                return parsed
    return list(DEFAULT_AGENT_EFFORTS.get(agent, ()))


def _list_opencode_models(opencode_bin: str) -> list[str]:
    code, out = _run_text([opencode_bin, "models"], timeout=10)
    if code != 0:
        return []
    models: list[str] = []
    for line in out.splitlines():
        token = line.strip().split()[0] if line.strip() else ""
        if token and "/" in token:
            models.append(token)
    return models


def _list_opencode_models_and_efforts(
    opencode_bin: str,
) -> tuple[list[str], dict[str, list[str]]]:
    code, out = _run_text([opencode_bin, "api", "model.list"], timeout=10)
    if code == 0 and out.strip():
        try:
            parsed = json.loads(out)
            items = parsed.get("data", []) if isinstance(parsed, dict) else parsed
            if isinstance(items, list):
                model_efforts: dict[str, list[str]] = {}
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    pid = item.get("providerID")
                    mid = item.get("id")
                    if not pid or not mid:
                        continue
                    full_id = f"{pid}/{mid}"
                    variants = [
                        str(v["id"]).strip()
                        for v in (item.get("variants") or [])
                        if isinstance(v, dict) and v.get("id")
                    ]
                    model_efforts[full_id] = variants
                if model_efforts:
                    ordered = sorted(model_efforts.keys())
                    return ordered, {k: model_efforts[k] for k in ordered}
        except json.JSONDecodeError:
            pass
    return _list_opencode_models(opencode_bin), {}


def _canonical_opencode_efforts(model_efforts: dict[str, list[str]]) -> list[str]:
    seen = {e for vals in model_efforts.values() for e in vals}
    ordered = [e for e in VALID_EFFORTS if e in seen]
    extra = sorted(e for e in seen if e not in VALID_EFFORTS)
    return ordered + extra


def probe_agent_efforts(
    agents: set[str],
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Probe live CLI effort/variant capabilities only for the requested agents."""
    targets = {a for a in agents if a in ("claude", "agy", "codex", "opencode")}
    agent_efforts: dict[str, list[str]] = {}
    oc_model_efforts: dict[str, list[str]] = {}
    if not targets:
        return agent_efforts, oc_model_efforts

    def _probe_one(name: str) -> tuple[str, Any]:
        if name == "opencode":
            oc_bin = find_binary("opencode")
            if not oc_bin:
                return name, {}
            _, me = _list_opencode_models_and_efforts(oc_bin)
            return name, me
        return name, _probe_cli_efforts(name, find_binary(name))

    if len(targets) == 1:
        name, val = _probe_one(next(iter(targets)))
        if name == "opencode":
            oc_model_efforts = val
        else:
            agent_efforts[name] = val
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(targets)) as pool:
            futs = [pool.submit(_probe_one, name) for name in sorted(targets)]
            for fut in futs:
                name, val = fut.result()
                if name == "opencode":
                    oc_model_efforts = val
                else:
                    agent_efforts[name] = val
    return agent_efforts, oc_model_efforts


def validate_slot_effort(
    slot: dict[str, Any],
    label: str,
    *,
    harness: str,
    agent_efforts: dict[str, list[str]],
    opencode_model_efforts: dict[str, list[str]],
) -> None:
    """Validate that a slot's effort/variant is supported by its target agent/model."""
    raw_agent = slot.get("agent")
    if harness in DISALLOWED_CURRENT_HARNESSES and raw_agent == "current":
        raise ValueError(
            f"{label}.agent cannot be 'current' for harness {harness!r} "
            f"(native subagents ignore concrete model/effort); use agent={harness!r} instead"
        )
    target_agent = harness if raw_agent == "current" else raw_agent
    if target_agent == "custom" or target_agent not in ("claude", "agy", "codex", "opencode"):
        return

    if target_agent == "opencode":
        model = str(slot.get("model") or "")
        if "#" in model:
            base_model, inline_var = model.split("#", 1)
        else:
            base_model, inline_var = model, None
        eff = inline_var or slot.get("effort")
        if eff and base_model in opencode_model_efforts:
            allowed = opencode_model_efforts[base_model]
            if not allowed:
                raise ValueError(
                    f"{label}: opencode model {base_model!r} does not support effort variants (got {eff!r})"
                )
            if eff not in allowed:
                raise ValueError(
                    f"{label}: effort {eff!r} is not supported by opencode model {base_model!r} "
                    f"(supported: {', '.join(allowed)})"
                )
        return

    eff = slot.get("effort")
    allowed = agent_efforts.get(target_agent) or list(DEFAULT_AGENT_EFFORTS.get(target_agent, ()))
    if eff and allowed and eff not in allowed:
        raise ValueError(
            f"{label}: effort {eff!r} is not supported by {target_agent} "
            f"(supported: {', '.join(allowed)})"
        )


def validate_slots_capabilities(
    named_slots: list[tuple[str, dict[str, Any]]],
    *,
    harness: str,
    agent_efforts: dict[str, list[str]] | None = None,
    opencode_model_efforts: dict[str, list[str]] | None = None,
) -> None:
    """Probe required agent capabilities and validate all named slots."""
    if agent_efforts is None or opencode_model_efforts is None:
        needed = {
            (harness if slot.get("agent") == "current" else str(slot.get("agent") or ""))
            for _lbl, slot in named_slots
            if isinstance(slot, dict)
        }
        probed_agents, probed_oc = probe_agent_efforts(needed)
        if agent_efforts is None:
            agent_efforts = probed_agents
        if opencode_model_efforts is None:
            opencode_model_efforts = probed_oc
    for label, slot in named_slots:
        if isinstance(slot, dict):
            validate_slot_effort(
                slot,
                label,
                harness=harness,
                agent_efforts=agent_efforts,
                opencode_model_efforts=opencode_model_efforts,
            )


def _list_agy_models(agy_bin: str) -> list[dict[str, str]]:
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


def _list_hc_templates(hc_bin: str) -> list[str]:
    code, out = _run_text([hc_bin, "templates", "--json"], timeout=5)
    if code != 0 or not out.strip():
        return []
    try:
        parsed = json.loads(out)
        items = parsed.get("templates", []) if isinstance(parsed, dict) else parsed
        if isinstance(items, list):
            return [str(t["name"]) for t in items if isinstance(t, dict) and t.get("name")]
    except json.JSONDecodeError:
        pass
    return [ln.strip().split()[0] for ln in out.splitlines() if ln.strip()]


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


def discover_capabilities(
    harness: str | None = None, *, include_models: bool = True
) -> dict[str, Any]:
    """Discover caller harness, installed CLIs, hc state, and live model/effort lists."""
    hc_bin = find_binary("hc")
    oc_bin = find_binary("opencode")
    claude_bin = find_binary("claude")
    agy_bin = find_binary("agy")
    codex_bin = find_binary("codex")

    current_harness = detect_harness(harness, hc_bin)
    oc_models: list[str] = []
    oc_model_efforts: dict[str, list[str]] = {}
    oc_efforts: list[str] = []
    agy_models: list[dict[str, str]] = []
    claude_efforts = list(DEFAULT_AGENT_EFFORTS["claude"])
    agy_efforts = list(DEFAULT_AGENT_EFFORTS["agy"])
    codex_efforts = list(DEFAULT_AGENT_EFFORTS["codex"])
    hc_templates: list[str] = []
    hc_machines: list[Any] = []

    if include_models:
        with concurrent.futures.ThreadPoolExecutor(max_workers=7) as pool:
            f_oc = pool.submit(_list_opencode_models_and_efforts, oc_bin) if oc_bin else None
            f_agy = pool.submit(_list_agy_models, agy_bin) if agy_bin else None
            f_cl_e = pool.submit(_probe_cli_efforts, "claude", claude_bin) if claude_bin else None
            f_ag_e = pool.submit(_probe_cli_efforts, "agy", agy_bin) if agy_bin else None
            f_cx_e = pool.submit(_probe_cli_efforts, "codex", codex_bin) if codex_bin else None
            f_tpl = pool.submit(_list_hc_templates, hc_bin) if hc_bin else None
            f_mch = pool.submit(_list_hc_machines, hc_bin) if hc_bin else None
            if f_oc:
                oc_models, oc_model_efforts = f_oc.result()
                oc_efforts = _canonical_opencode_efforts(oc_model_efforts)
            agy_models = f_agy.result() if f_agy else []
            if f_cl_e:
                claude_efforts = f_cl_e.result()
            if f_ag_e:
                agy_efforts = f_ag_e.result()
            if f_cx_e:
                codex_efforts = f_cx_e.result()
            hc_templates = f_tpl.result() if f_tpl else []
            hc_machines = f_mch.result() if f_mch else []

    return {
        "current_harness": current_harness,
        "models_probed": bool(include_models),
        "hc_available": bool(hc_bin),
        "hc_path": hc_bin,
        "hc_terminal_id": os.environ.get("HC_TERMINAL_ID") or None,
        "hc_templates": hc_templates,
        "hc_machines": hc_machines,
        "agents": {
            "opencode": {
                "installed": bool(oc_bin),
                "path": oc_bin,
                "supports_effort": EFFORT_SUPPORT["opencode"],
                "efforts": oc_efforts,
                "models": oc_models,
                "model_efforts": oc_model_efforts,
            },
            "claude": {
                "installed": bool(claude_bin),
                "path": claude_bin,
                "supports_effort": EFFORT_SUPPORT["claude"],
                "efforts": claude_efforts,
            },
            "agy": {
                "installed": bool(agy_bin),
                "path": agy_bin,
                "supports_effort": EFFORT_SUPPORT["agy"],
                "efforts": agy_efforts,
                "models": agy_models,
            },
            "codex": {
                "installed": bool(codex_bin),
                "path": codex_bin,
                "supports_effort": EFFORT_SUPPORT["codex"],
                "efforts": codex_efforts,
            },
        },
    }


def _sanitize_hc_name(prefix: str, suffix: str = "") -> str:
    clean_suf = re.sub(r"[^a-z0-9_-]+", "-", suffix.lower()).strip("-_")
    clean_pre = re.sub(r"[^a-z0-9_-]+", "-", prefix.lower()).strip("-_")
    clean_pre = re.sub(r"^[^a-z0-9]+", "", clean_pre) or "task"
    if clean_suf:
        max_pre = max(1, 32 - len(clean_suf) - 1)
        candidate = f"{clean_pre[:max_pre].rstrip('-_') or 't'}-{clean_suf}"
    else:
        candidate = clean_pre[:32]
    candidate = candidate[:32].rstrip("-_") or "task"
    if not HC_NAME_RE.match(candidate):
        raise ValueError(f"cannot build valid hc terminal name from {prefix!r} / {suffix!r}")
    return candidate


def build_agent_argv(
    agent: str,
    model: str | None = None,
    effort: str | None = None,
    agent_bin: str | None = None,
    prompt: str | None = None,
    read_only: bool = False,
    custom_cmd: list[str] | None = None,
) -> tuple[list[str], bool]:
    """Build interactive CLI argv for an external agent and report if prompt is inline."""
    if agent == "current" or agent not in VALID_AGENTS:
        raise ValueError(f"cannot build external argv for agent {agent!r}")

    if agent == "custom":
        if not custom_cmd or not all(isinstance(s, str) and s.strip() for s in custom_cmd):
            raise ValueError("custom agent requires a non-empty command list")
        return list(custom_cmd), False

    bin_path = agent_bin or find_binary(agent) or agent
    has_prompt = bool(prompt)

    if agent == "opencode":
        argv = [bin_path, "mini"]
        model_arg = (
            f"{model}#{effort}" if (model and effort and "#" not in model) else model
        )
        if model_arg:
            argv.extend(["-m", model_arg])
        # Omit `--agent plan` on read_only: OpenCode's plan agent blocks writing reply files
        # and confuses `hc send` completion signals; read-only is enforced via prompt instead.
        if prompt:
            argv.extend(["-p", prompt])
        return argv, has_prompt

    if agent == "claude":
        argv = [bin_path]
        if model:
            argv.extend(["--model", model])
        if effort:
            argv.extend(["--effort", effort])
        if read_only:
            argv.extend(["--tools", "Read,Grep,Glob"])
        if prompt:
            argv.append(prompt)
        return argv, has_prompt

    if agent == "codex":
        argv = [bin_path, "--no-daemon"]
        if model:
            argv.extend(["--model", model])
        if effort:
            argv.extend(["-c", f"model_reasoning_effort={effort}"])
        if read_only:
            argv.extend(["--sandbox", "read-only"])
        if prompt:
            argv.append(prompt)
        return argv, has_prompt

    # agy
    argv = [bin_path]
    if model:
        argv.extend(["--model", model])
    if effort:
        argv.extend(["--effort", effort])
    # Always use accept-edits: `--mode plan` blocks writing reply_file on delegated runs;
    # read-only is enforced via prompt instead.
    argv.extend(["--mode", "accept-edits"])
    if prompt:
        argv.extend(["-i", prompt])
    return argv, has_prompt


def build_hc_run_cmd(
    hc_bin: str,
    name: str,
    cwd: str,
    agent_argv: list[str],
    labels: dict[str, str] | None = None,
    on_machine: str | None = None,
    no_parent: bool = False,
) -> list[str]:
    """Build an `hc run --bg --json` command launching an interactive worker."""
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
    cmd.extend(agent_argv)
    return cmd


def _extract_status(info: dict[str, Any] | None) -> str | None:
    if not isinstance(info, dict):
        return None
    raw = info.get("status")
    if isinstance(raw, dict):
        return raw.get("state") or raw.get("status")
    return raw if isinstance(raw, str) else None


def _reply_candidates(
    reply_dir: Path,
    base_name: str,
    *,
    fallback_dir: Path = Path("/tmp/herdr-delegate"),
) -> list[Path]:
    """Return candidate reply paths, adding /tmp/herdr-delegate only for the default directory."""
    candidates = [reply_dir / f"{base_name}.md"]
    default_dir = Path(tempfile.gettempdir()) / "herdr-delegate"
    if reply_dir == default_dir and fallback_dir != reply_dir:
        candidates.append(fallback_dir / f"{base_name}.md")
    return candidates


def collect_terminals(
    terminals: list[str],
    *,
    reply_dir: Path,
    lines: int = 200,
    keep: bool = False,
    hc_bin: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """Collect replies/status from delegated hc terminals and clean up finished ones."""
    hc = hc_bin or find_binary("hc")
    if not hc:
        raise ValueError("hc binary not found")

    results: list[dict[str, Any]] = []
    blocked: list[str] = []
    cleaned: list[str] = []

    for term in terminals:
        g_code, g_json, _, g_err = _run_json_cmd([hc, "get", "--json", term], timeout=10)
        info = g_json if g_code == 0 and isinstance(g_json, dict) else {}
        state = info.get("state")
        status = _extract_status(info)
        address = info.get("address") or term
        base_name = term.split("/", 1)[-1]

        if status == "blocked":
            _, _, scr_out, _ = _run_json_cmd([hc, "read", "--lines", "40", address], timeout=10)
            blocked.append(term)
            results.append(
                {
                    "terminal": term,
                    "address": address,
                    "state": state,
                    "status": "blocked",
                    "blocked": True,
                    "source": "hc_read",
                    "reply": scr_out,
                    "cleaned": False,
                }
            )
            continue

        reply_text = ""
        source = "none"
        reply_file_str: str | None = None
        for reply_path in _reply_candidates(reply_dir, base_name):
            if reply_path.is_file():
                content = reply_path.read_text(encoding="utf-8")
                if content.strip():
                    reply_text = content
                    source = "reply_file"
                    reply_file_str = str(reply_path)
                    break

        if source == "none" and g_code == 0:
            r_code, _, r_out, _ = _run_json_cmd(
                [hc, "read", "--lines", str(lines), address], timeout=15
            )
            if r_code == 0:
                reply_text = r_out
                source = "hc_read"

        was_cleaned = False
        if not keep and g_code == 0 and status != "working":
            if state == "live":
                _run_json_cmd([hc, "kill", address], timeout=15)
            rm_code, _, _, _ = _run_json_cmd([hc, "rm", address], timeout=15)
            if rm_code == 0:
                was_cleaned = True
                cleaned.append(term)

        entry: dict[str, Any] = {
            "terminal": term,
            "address": address,
            "state": state,
            "status": status,
            "blocked": False,
            "source": source,
            "reply": reply_text,
            "cleaned": was_cleaned,
        }
        if reply_file_str:
            entry["reply_file"] = reply_file_str
        if g_code != 0 and g_err.strip():
            entry["error"] = g_err.strip()
        results.append(entry)

    exit_code = 3 if blocked else 0
    return exit_code, {"results": results, "blocked": blocked, "cleaned": cleaned}


def cleanup_terminals(
    *,
    prefix: str | None = None,
    labels: list[str] | None = None,
    include_live: bool = False,
    dry_run: bool = False,
    hc_bin: str | None = None,
) -> dict[str, Any]:
    """Sweep finished (or live with --include-live) delegated hc terminals by prefix/labels."""
    if not prefix and not labels:
        raise ValueError("pass --prefix and/or at least one --label K=V")
    hc = hc_bin or find_binary("hc")
    if not hc:
        raise ValueError("hc binary not found")

    cmd = [hc, "ls", "--all", "--json"]
    for lbl in labels or []:
        cmd.extend(["--label", lbl])
    code, parsed, stdout, stderr = _run_json_cmd(cmd, timeout=10)
    if code != 0:
        raise RuntimeError(f"hc ls failed: {stderr.strip() or stdout.strip()}")

    items: list[dict[str, Any]] = []
    if isinstance(parsed, dict) and isinstance(parsed.get("terminals"), list):
        items = [t for t in parsed["terminals"] if isinstance(t, dict)]
    elif stdout.strip():
        try:
            raw = json.loads(stdout)
            if isinstance(raw, list):
                items = [t for t in raw if isinstance(t, dict)]
        except json.JSONDecodeError:
            items = []

    self_id = os.environ.get("HC_TERMINAL_ID") or ""
    matched: list[str] = []
    removed: list[str] = []
    skipped_live: list[str] = []

    for item in items:
        addr = str(item.get("address") or "")
        name = str(item.get("name") or "")
        state = item.get("state")
        if self_id and addr == self_id:
            continue
        if prefix and not name.startswith(prefix):
            continue
        target = name or addr
        if not target:
            continue
        matched.append(target)
        if dry_run:
            continue
        if state == "live" and not include_live:
            skipped_live.append(target)
            continue
        rm_target = addr or target
        if state == "live":
            _run_json_cmd([hc, "kill", rm_target], timeout=15)
        rm_code, _, _, _ = _run_json_cmd([hc, "rm", rm_target], timeout=15)
        if rm_code == 0:
            removed.append(target)

    return {
        "matched": matched,
        "removed": removed,
        "skipped_live": skipped_live,
        "dry_run": dry_run,
    }


def _read_prompt(args: argparse.Namespace) -> str | None:
    if args.prompt and args.prompt_file:
        raise ValueError("pass either --prompt or --prompt-file, not both")
    if args.prompt_file:
        return Path(args.prompt_file).read_text(encoding="utf-8")
    return args.prompt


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


def _resolve_target(args: argparse.Namespace, harness: str) -> dict[str, Any]:
    agent = args.agent
    if not agent or agent == "current":
        raise ValueError("specify --agent (opencode|claude|agy|codex|custom)")
    if agent not in VALID_AGENTS:
        raise ValueError(f"--agent must be one of {VALID_AGENTS[1:]}, got {agent!r}")
    effort = args.effort
    if effort is not None and effort not in VALID_EFFORTS:
        raise ValueError(f"--effort must be one of {VALID_EFFORTS}, got {effort!r}")
    return {
        "harness": harness,
        "role": args.role,
        "tier": args.tier,
        "agent": agent,
        "model": args.model,
        "effort": effort,
        "custom_cmd": _parse_custom_cmd(args.custom_cmd),
        "on": args.on,
        "read_only": bool(args.read_only or args.role == "explorer"),
    }


def cmd_discover(args: argparse.Namespace) -> int:
    try:
        info = discover_capabilities(harness=args.harness, include_models=not args.no_models)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(info, indent=2))
    return 0


def cmd_launch(args: argparse.Namespace) -> int:
    try:
        hc_bin = find_binary("hc")
        harness = detect_harness(args.harness, hc_bin)
        target = _resolve_target(args, harness)
        prompt = _read_prompt(args)
        hc_cmd_bin = hc_bin or "hc"
        agent = target["agent"]
        on_machine = target["on"]
        read_only = target["read_only"]

        if agent != "custom":
            validate_slots_capabilities(
                [
                    (
                        target["tier"] or target["role"],
                        {
                            "agent": agent,
                            "model": target["model"],
                            "effort": target["effort"],
                        },
                    )
                ],
                harness=harness,
            )

        agent_bin = None if (args.dry_run or agent == "custom") else find_binary(agent)
        if not args.dry_run and not hc_bin:
            raise ValueError("hc binary not found")
        if not args.dry_run and agent != "custom" and not agent_bin:
            raise ValueError(f"agent binary {agent!r} not found")

        pass_inline = None if args.no_inline_prompt else prompt
        agent_argv, prompt_inline = build_agent_argv(
            agent=agent,
            model=target["model"],
            effort=target["effort"],
            agent_bin=agent_bin,
            prompt=pass_inline,
            read_only=read_only,
            custom_cmd=target["custom_cmd"],
        )
        labels = {
            "herdr-delegate.agent": agent,
            "herdr-delegate.role": target["role"],
            "herdr-delegate.harness": harness,
        }
        if read_only:
            labels["herdr-delegate.mode"] = "read-only"
        if target["tier"]:
            labels["herdr-delegate.tier"] = target["tier"]
        if target["model"]:
            labels["herdr-delegate.model"] = target["model"]
        if args.task_id:
            labels["herdr-delegate.task"] = args.task_id

        hc_cmd = build_hc_run_cmd(
            hc_bin=hc_cmd_bin,
            name=args.name,
            cwd=args.cwd,
            agent_argv=agent_argv,
            labels=labels,
            on_machine=on_machine,
            no_parent=args.no_parent,
        )
    except (ValueError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    reply_file = args.reply_file or str(
        Path(tempfile.gettempdir()) / "herdr-delegate" / f"{args.name}.md"
    )
    result: dict[str, Any] = {
        "terminal": f"{on_machine}/{args.name}" if on_machine else args.name,
        "harness": harness,
        "role": target["role"],
        "read_only": read_only,
        "agent": agent,
        "model": target["model"],
        "effort": target["effort"],
        "effort_applied": effort_is_applied(agent, target["effort"], target["model"]),
        "warnings": [],
        "tier": target["tier"],
        "on": on_machine,
        "prompt_inline": prompt_inline,
        "reply_file": reply_file,
        "cmd": hc_cmd,
    }
    if args.dry_run:
        result["dry_run"] = True
        print(json.dumps(result, indent=2))
        return 0

    Path(reply_file).parent.mkdir(parents=True, exist_ok=True)
    code, run_json, stdout, stderr = _run_json_cmd(hc_cmd, timeout=60)
    if code != 0:
        print(
            json.dumps({"error": "hc run failed", "code": code, "stderr": stderr.strip(), "stdout": stdout.strip()}),
            file=sys.stderr,
        )
        return 1

    address = (run_json or {}).get("address") or result["terminal"]
    result["address"] = address
    if run_json:
        result["launch"] = run_json

    if prompt and not prompt_inline:
        w_code, _, _, w_err = _run_json_cmd(
            [hc_cmd_bin, "wait", "--json", "--timeout", str(args.wait_ready_timeout), address],
            timeout=args.wait_ready_timeout + 15,
        )
        if w_code != 0:
            _, _, scr_out, _ = _run_json_cmd([hc_cmd_bin, "read", "--lines", "40", address], timeout=10)
            print(
                json.dumps({"error": "worker readiness wait failed", "target": address, "stderr": w_err.strip(), "screen": scr_out}),
                file=sys.stderr,
            )
            return 1
        s_code, s_json, s_out, s_err = _run_json_cmd(
            [hc_cmd_bin, "send", "--json", address, prompt], timeout=75
        )
        if s_code != 0:
            _, _, scr_out, _ = _run_json_cmd([hc_cmd_bin, "read", "--lines", "40", address], timeout=10)
            print(
                json.dumps({"error": "hc send failed", "target": address, "stderr": s_err.strip(), "stdout": s_out.strip(), "screen": scr_out}),
                file=sys.stderr,
            )
            return 1
        result["send"] = s_json or {"sent": True}

    print(json.dumps(result, indent=2))
    return 0


def cmd_collect(args: argparse.Namespace) -> int:
    try:
        code, payload = collect_terminals(
            args.terminals,
            reply_dir=Path(args.reply_dir),
            lines=args.lines,
            keep=args.keep,
        )
    except (ValueError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(payload, indent=2))
    return code


def cmd_cleanup(args: argparse.Namespace) -> int:
    try:
        payload = cleanup_terminals(
            prefix=args.prefix,
            labels=args.label,
            include_live=args.include_live,
            dry_run=args.dry_run,
        )
    except (ValueError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(payload, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for herdr_delegate."""
    parser = argparse.ArgumentParser(description="Herdr cross-agent delegation engine")
    parser.add_argument(
        "--harness",
        help="Override caller harness profile name (agy|claude|opencode|codex|default)",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_disc = sub.add_parser("discover", help="Discover caller harness, installed agents, models, efforts, and hc")
    disc_grp = p_disc.add_mutually_exclusive_group()
    disc_grp.add_argument("--with-models", action="store_true", help="Probe live model/effort/template/machine lists (default)")
    disc_grp.add_argument("--no-models", action="store_true", help="Skip live model/effort/template/machine probes")
    p_disc.set_defaults(func=cmd_discover)

    p_collect = sub.add_parser("collect", help="Collect replies/status from hc terminals and clean up finished ones")
    p_collect.add_argument("terminals", nargs="+", help="Terminal names or addresses")
    p_collect.add_argument(
        "--reply-dir",
        default=str(Path(tempfile.gettempdir()) / "herdr-delegate"),
        help="Directory holding <name>.md reply files",
    )
    p_collect.add_argument("--lines", type=int, default=200, help="Fallback hc read lines")
    p_collect.add_argument("--keep", action="store_true", help="Do not kill/rm finished terminals")
    p_collect.set_defaults(func=cmd_collect)

    p_clean = sub.add_parser("cleanup", help="Clean up delegated hc terminals matching prefix/labels")
    p_clean.add_argument("--prefix", help="Match terminal name prefix")
    p_clean.add_argument("--label", action="append", help="Filter hc ls with K=V label (repeatable)")
    p_clean.add_argument("--include-live", action="store_true", help="Also kill/rm live terminals")
    p_clean.add_argument("--dry-run", action="store_true", help="List matched terminals without killing/removing")
    p_clean.set_defaults(func=cmd_cleanup)

    p_launch = sub.add_parser("launch", help="Launch an interactive worker or explorer terminal via hc")
    p_launch.add_argument("--name", required=True, help="Unique hc terminal name")
    p_launch.add_argument("--cwd", default=".", help="Working directory")
    p_launch.add_argument("--role", default="worker", choices=VALID_ROLES, help="Role: worker|explorer|planner")
    p_launch.add_argument("--tier", help="Optional tier label (e.g. cheap|mid|strong)")
    p_launch.add_argument("--agent", required=True, help="Explicit agent (opencode|claude|agy|codex|custom)")
    p_launch.add_argument("--model", help="Explicit model")
    p_launch.add_argument("--effort", help="Explicit effort")
    p_launch.add_argument("--custom-cmd", help="JSON array command when --agent custom")
    p_launch.add_argument("--read-only", action="store_true", help="Launch agent in read-only/plan mode")
    p_launch.add_argument("--prompt", help="Initial prompt text")
    p_launch.add_argument("--prompt-file", help="Path to file containing initial prompt")
    p_launch.add_argument("--reply-file", help="Path for worker's structured reply")
    p_launch.add_argument("--task-id", help="Optional task ID label (e.g. T1)")
    p_launch.add_argument("--on", help="Remote hc machine name")
    p_launch.add_argument("--no-parent", action="store_true", help="Pass --no-parent to hc run")
    p_launch.add_argument("--no-inline-prompt", action="store_true", help="Wait for readiness then send prompt via hc send")
    p_launch.add_argument("--wait-ready-timeout", type=int, default=30, help="Readiness timeout in seconds")
    p_launch.add_argument("--dry-run", action="store_true", help="Print planned command without launching")
    p_launch.set_defaults(func=cmd_launch)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
