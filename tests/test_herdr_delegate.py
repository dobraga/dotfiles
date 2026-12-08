from __future__ import annotations

import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "herdr-delegate" / "scripts"
SCRIPT_PATH = SCRIPTS / "herdr_delegate.py"
sys.path.insert(0, str(SCRIPTS))
import herdr_delegate as hd  # noqa: E402


def test_default_config_path_belongs_to_plan_tasks() -> None:
    assert hd.DEFAULT_CONFIG_PATH == Path.home() / ".config" / "plan-tasks" / "routing.json"


def test_detect_harness_precedence(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in list(hd.os.environ.keys()):
        if k.startswith(("ANTIGRAVITY_", "CLAUDE_CODE_", "OPENCODE_", "CODEX_")) or k in (
            "CLAUDECODE",
            "OPENCODE",
            "HERDR_HARNESS",
            "HC_TERMINAL_ID",
        ):
            monkeypatch.delenv(k, raising=False)

    assert hd.detect_harness(cli_harness="Claude") == "claude"

    monkeypatch.setenv("HERDR_HARNESS", "opencode")
    assert hd.detect_harness() == "opencode"
    monkeypatch.delenv("HERDR_HARNESS")

    monkeypatch.setenv("ANTIGRAVITY_AGENT", "1")
    assert hd.detect_harness() == "agy"
    monkeypatch.delenv("ANTIGRAVITY_AGENT")

    monkeypatch.setenv("CLAUDECODE", "1")
    assert hd.detect_harness() == "claude"
    monkeypatch.delenv("CLAUDECODE")

    monkeypatch.setenv("OPENCODE", "1")
    assert hd.detect_harness() == "opencode"
    monkeypatch.delenv("OPENCODE")

    monkeypatch.setenv("CODEX_HOME", "/tmp")
    assert hd.detect_harness() == "codex"
    monkeypatch.delenv("CODEX_HOME")

    monkeypatch.setenv("HC_TERMINAL_ID", "t77")
    monkeypatch.setattr(
        hd,
        "_run_text",
        lambda cmd, timeout=5: (0, json.dumps({"status": {"app": "antigravity"}})),
    )
    assert hd.detect_harness(hc_bin="/usr/local/bin/hc") == "agy"


def test_save_and_load_routing_per_harness_v2(tmp_path: Path) -> None:
    cfg = tmp_path / "nested" / "routing.json"
    agy_profile = {
        "planner": {"agent": "current", "model": "gemini-4-neon-high", "effort": "high"},
        "explorer": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
        "workers": {
            "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
            "mid": {"agent": "current", "model": "gemini-4-argon", "effort": "medium"},
            "strong": {"agent": "current", "model": "gemini-4-neon-high", "effort": "high"},
        },
    }
    claude_profile = {
        "planner": {"agent": "current", "model": "opus", "effort": "high"},
        "workers": {"cheap": {"agent": "claude", "model": "haiku", "effort": "low"}},
    }
    hd.save_routing(agy_profile, cfg, harness="agy")
    hd.save_routing(claude_profile, cfg, harness="claude")

    assert stat.S_IMODE(cfg.stat().st_mode) == 0o600
    assert hd.load_routing(cfg, "agy") == agy_profile
    assert hd.load_routing(cfg, "claude") == claude_profile
    assert hd.load_routing(cfg, "opencode") is None

    raw = json.loads(cfg.read_text(encoding="utf-8"))
    assert raw["version"] == 2
    assert sorted(raw["profiles"].keys()) == ["agy", "claude"]

    # Non-v2 legacy file is cleanly ignored (no backward compatibility)
    cfg.write_text(json.dumps(agy_profile), encoding="utf-8")
    assert hd.load_routing(cfg, "agy") is None


@pytest.mark.parametrize(
    "bad",
    [
        "not-a-dict",
        {"planner": {"agent": "unknown", "model": "x"}, "workers": {"cheap": {"agent": "claude", "model": "haiku"}}},
        {"planner": {"agent": "current", "model": "opus", "effort": "high"}, "workers": {}},
        {"planner": {"agent": "current", "model": "opus", "effort": "high"}, "workers": {"invalid-tier": {"agent": "claude", "model": "haiku", "effort": "low"}}},
        {"planner": {"agent": "current", "model": "opus", "effort": "high"}, "workers": {"cheap": {"agent": "opencode", "effort": "low"}}},
        {"planner": {"agent": "current", "effort": "high"}, "workers": {"cheap": {"agent": "current", "model": "haiku", "effort": "low"}}},
        {"planner": {"agent": "current", "model": "opus", "effort": "high"}, "workers": {"cheap": {"agent": "current", "effort": "low"}}},
        {"planner": {"agent": "current", "model": "opus", "effort": "high"}, "workers": {"cheap": {"agent": "current", "model": "haiku"}}},
        {"planner": {"agent": "current", "model": "opus"}, "workers": {"cheap": {"agent": "current", "model": "haiku", "effort": "low"}}},
        {"planner": {"agent": "current", "model": "opus", "effort": "high"}, "workers": {"cheap": {"agent": "claude", "model": "haiku", "effort": "turbo"}}},
    ],
)
def test_validate_profile_rejects_invalid_inputs(bad: object) -> None:
    with pytest.raises(ValueError):
        hd.validate_profile(bad)


def test_analyze_delegation_native_vs_external() -> None:
    native = {
        "planner": {"agent": "current", "model": "opus"},
        "explorer": {"agent": "current", "model": "haiku"},
        "workers": {
            "cheap": {"agent": "current", "model": "haiku"},
            "strong": {"agent": "current", "model": "opus"},
        },
    }
    assert hd.analyze_delegation(native) == (False, [])

    mixed = {
        "planner": {"agent": "current", "model": "opus"},
        "explorer": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
        "workers": {
            "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
            "strong": {"agent": "current", "model": "opus"},
        },
    }
    assert hd.analyze_delegation(mixed) == (True, ["explorer", "workers.cheap"])


def test_discover_env_reports_harness_profiles_and_delegation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "routing.json"
    hd.save_routing(
        {
            "planner": {"agent": "current", "model": "gemini-4-neon-high", "effort": "high"},
            "workers": {"cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"}},
        },
        cfg,
        harness="agy",
    )
    hd.save_routing(
        {
            "planner": {"agent": "current", "model": "opus", "effort": "high"},
            "workers": {"cheap": {"agent": "current", "model": "haiku", "effort": "low"}},
        },
        cfg,
        harness="claude",
    )

    bins = {
        "hc": "/usr/local/bin/hc",
        "opencode": "/Users/test/.opencode/bin/opencode",
        "claude": "/usr/local/bin/claude",
        "agy": None,
        "codex": None,
    }
    monkeypatch.setattr(hd, "find_binary", lambda name: bins.get(name))
    monkeypatch.setenv("HC_TERMINAL_ID", "t58")

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd == ["/Users/test/.opencode/bin/opencode", "models"]:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout="opencode-go/deepseek-v4.1-flash\nopencode-go/glm-5.3-flash\n",
                stderr="",
            )
        if cmd == ["/usr/local/bin/hc", "templates", "--json"]:
            return subprocess.CompletedProcess(
                cmd, 0, stdout=json.dumps({"templates": [{"name": "claude-chat"}]}), stderr=""
            )
        if cmd == ["/usr/local/bin/hc", "machine", "ls", "--json"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="[]", stderr="")
        raise AssertionError(f"unexpected cmd: {cmd}")

    monkeypatch.setattr(subprocess, "run", fake_run)

    env_agy = hd.discover_env(cfg, harness="agy")
    assert env_agy["current_harness"] == "agy"
    assert env_agy["all_harnesses"] == ["agy", "claude"]
    assert env_agy["needs_delegate"] is True
    assert env_agy["external_slots"] == ["workers.cheap"]
    assert env_agy["agents"]["opencode"]["models"] == [
        "opencode-go/deepseek-v4.1-flash",
        "opencode-go/glm-5.3-flash",
    ]
    assert env_agy["hc_templates"] == ["claude-chat"]

    env_claude = hd.discover_env(cfg, harness="claude")
    assert env_claude["current_harness"] == "claude"
    assert env_claude["needs_delegate"] is False
    assert env_claude["external_slots"] == []


def test_build_agent_argv_variants_and_read_only() -> None:
    oc, inline_oc = hd.build_agent_argv(
        "opencode", model="opencode-go/deepseek-v4.1-flash", agent_bin="/bin/opencode", prompt="fix"
    )
    assert oc == ["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash", "-p", "fix"]
    assert inline_oc is True

    oc_ro, _ = hd.build_agent_argv(
        "opencode", model="opencode-go/deepseek-v4.1-flash", agent_bin="/bin/opencode", prompt="scan", read_only=True
    )
    assert oc_ro == ["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash", "--agent", "plan", "-p", "scan"]

    cl_ro, _ = hd.build_agent_argv("claude", model="haiku", effort="low", agent_bin="/bin/claude", prompt="scan", read_only=True)
    assert cl_ro == ["/bin/claude", "--model", "haiku", "--effort", "low", "--tools", "Read,Grep,Glob", "scan"]

    agy_ro, _ = hd.build_agent_argv("agy", model="gemini-4-hydrogen-low", agent_bin="/bin/agy", prompt="scan", read_only=True)
    assert agy_ro == ["/bin/agy", "--model", "gemini-4-hydrogen-low", "--mode", "plan", "-i", "scan"]

    cdx_ro, _ = hd.build_agent_argv("codex", model="gpt-5", agent_bin="/bin/codex", prompt="scan", read_only=True)
    assert cdx_ro == ["/bin/codex", "--no-daemon", "--model", "gpt-5", "--sandbox", "read-only", "scan"]

    cust, cust_inline = hd.build_agent_argv("custom", custom_cmd=["my-agent", "--ro"])
    assert cust == ["my-agent", "--ro"]
    assert cust_inline is False

    with pytest.raises(ValueError):
        hd.build_agent_argv("current")
    with pytest.raises(ValueError):
        hd.build_agent_argv("unknown")


def test_build_hc_run_cmd_options() -> None:
    cmd = hd.build_hc_run_cmd(
        hc_bin="/usr/local/bin/hc",
        name="slug-t1",
        cwd="/tmp/repo",
        agent_argv=["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash"],
        labels={"herdr-delegate.tier": "cheap", "herdr-delegate.task": "T1"},
        on_machine="gpu-box",
        no_parent=True,
    )
    assert cmd == [
        "/usr/local/bin/hc",
        "run",
        "--bg",
        "--json",
        "--name",
        "slug-t1",
        "--cwd",
        "/tmp/repo",
        "--on",
        "gpu-box",
        "--no-parent",
        "--label",
        "herdr-delegate.tier=cheap",
        "--label",
        "herdr-delegate.task=T1",
        "--",
        "/bin/opencode",
        "mini",
        "-m",
        "opencode-go/deepseek-v4.1-flash",
    ]


def test_parse_plan_single_file_spec_and_groups(tmp_path: Path) -> None:
    plan = tmp_path / "plan-demo.md"
    plan.write_text(
        """# Plan: Demo
Status: pending

# Spec
Terms: none

| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Create module | low | cheap | Create `src/a.py` | - | 1 | V1 |
| T2 Wire app | medium | mid | Modify `src/main.py` | T1 | 2 | V1, V2 |
| T3 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-demo.md` | T1, T2 | 3 | `python3 -I verify_plan.py docs/tasks/plan-demo.md` exits 0 or 1 |

```verify
V1: pytest tests/test_a.py
V2: pytest tests/test_main.py
```
""",
        encoding="utf-8",
    )
    parsed = hd.parse_plan(plan)
    assert parsed["checks"] == {"V1": "pytest tests/test_a.py", "V2": "pytest tests/test_main.py"}
    assert [g["group"] for g in parsed["groups"]] == [1, 2]
    assert parsed["verify_task"]["id"] == "T3"


def test_cli_launch_dry_run_resolves_harness_explorer_and_machine(tmp_path: Path) -> None:
    cfg = tmp_path / "routing.json"
    hd.save_routing(
        {
            "planner": {"agent": "current", "model": "gemini-4-neon-high", "effort": "high"},
            "workers": {
                "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low", "on": "gpu-box"},
            },
        },
        cfg,
        harness="agy",
    )
    hd.save_routing(
        {
            "planner": {"agent": "current", "model": "opencode-go/glm-5.3-flash", "effort": "medium"},
            "explorer": {"agent": "custom", "cmd": ["my-exp", "--flag"]},
            "workers": {"cheap": {"agent": "claude", "model": "haiku", "effort": "low"}},
        },
        cfg,
        harness="opencode",
    )

    res_agy = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "agy",
            "launch",
            "--dry-run",
            "--role",
            "explorer",
            "--name",
            "demo-exp-1",
            "--cwd",
            str(tmp_path),
            "--prompt",
            "Inspect foo",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_agy.returncode == 0, res_agy.stderr
    out_agy = json.loads(res_agy.stdout)
    assert out_agy["harness"] == "agy"
    assert out_agy["read_only"] is True
    assert out_agy["on"] == "gpu-box"
    assert out_agy["terminal"] == "gpu-box/demo-exp-1"

    res_oc = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "opencode",
            "launch",
            "--dry-run",
            "--role",
            "explorer",
            "--name",
            "demo-exp-2",
            "--cwd",
            str(tmp_path),
            "--prompt",
            "Inspect bar",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_oc.returncode == 0, res_oc.stderr
    out_oc = json.loads(res_oc.stdout)
    assert out_oc["harness"] == "opencode"
    assert out_oc["agent"] == "custom"
    assert out_oc["cmd"][-2:] == ["my-exp", "--flag"]
