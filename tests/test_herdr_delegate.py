from __future__ import annotations

import json
import os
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


def test_validate_and_save_routing_round_trip(tmp_path: Path) -> None:
    cfg = tmp_path / "nested" / "routing.json"
    payload = {
        "planner": {"agent": "current"},
        "workers": {
            "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
            "mid": {"agent": "claude", "model": "sonnet", "effort": "medium"},
            "strong": {"agent": "agy", "model": "gemini-neon"},
        },
    }
    saved = hd.save_routing(payload, cfg)
    assert saved == cfg
    assert stat.S_IMODE(cfg.stat().st_mode) == 0o600
    assert hd.load_routing(cfg) == payload


@pytest.mark.parametrize(
    "bad",
    [
        "not-a-dict",
        {"planner": {"agent": "unknown"}, "workers": {"cheap": {"agent": "claude"}}},
        {"planner": {"agent": "current"}, "workers": {}},
        {"planner": {"agent": "current"}, "workers": {"invalid-tier": {"agent": "claude"}}},
        {"planner": {"agent": "current"}, "workers": {"cheap": {"agent": "opencode"}}},
        {"planner": {"agent": "current"}, "workers": {"cheap": {"agent": "claude", "effort": "turbo"}}},
    ],
)
def test_validate_routing_rejects_invalid_inputs(bad: object) -> None:
    with pytest.raises(ValueError):
        hd.validate_routing(bad)  # type: ignore[arg-type]


def test_discover_env_reports_binaries_models_and_saved_routing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "routing.json"
    hd.save_routing(
        {
            "planner": {"agent": "current"},
            "workers": {"cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"}},
        },
        cfg,
    )

    bins = {
        "hc": "/usr/local/bin/hc",
        "opencode": "/Users/test/.opencode/bin/opencode",
        "claude": "/usr/local/bin/claude",
        "agy": None,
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
    env = hd.discover_env(cfg)
    assert env["hc_available"] is True
    assert env["hc_terminal_id"] == "t58"
    assert env["agents"]["opencode"] == {
        "installed": True,
        "path": "/Users/test/.opencode/bin/opencode",
        "models": ["opencode-go/deepseek-v4.1-flash", "opencode-go/glm-5.3-flash"],
    }
    assert env["agents"]["claude"]["installed"] is True
    assert env["agents"]["agy"] == {"installed": False, "path": None, "models": []}
    assert env["agents"]["codex"] == {"installed": False, "path": None}
    assert env["hc_templates"] == ["claude-chat"]
    assert env["hc_machines"] == []
    assert env["saved_routing"]["workers"]["cheap"]["model"] == "opencode-go/deepseek-v4.1-flash"


def test_build_agent_argv_variants() -> None:
    argv_oc, inline_oc = hd.build_agent_argv(
        "opencode",
        model="opencode-go/deepseek-v4.1-flash",
        agent_bin="/bin/opencode",
        prompt="fix bug",
    )
    assert argv_oc == ["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash", "-p", "fix bug"]
    assert inline_oc is True

    argv_oc_no_p, inline_oc_no_p = hd.build_agent_argv(
        "opencode", model="opencode-go/deepseek-v4.1-flash", agent_bin="/bin/opencode"
    )
    assert argv_oc_no_p == ["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash"]
    assert inline_oc_no_p is False

    argv_cl, inline_cl = hd.build_agent_argv(
        "claude", model="haiku", effort="low", agent_bin="/bin/claude", prompt="hello"
    )
    assert argv_cl == ["/bin/claude", "--model", "haiku", "--effort", "low", "hello"]
    assert inline_cl is True

    argv_agy, inline_agy = hd.build_agent_argv(
        "agy", model="gemini-hydrogen", agent_bin="/bin/agy", prompt="do work"
    )
    assert argv_agy == ["/bin/agy", "--model", "gemini-hydrogen", "--mode", "accept-edits", "-i", "do work"]
    assert inline_agy is True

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
    with pytest.raises(ValueError):
        hd.build_hc_run_cmd("hc", "bad name!", "/tmp", ["opencode"])


def test_parse_plan_single_file_spec_and_groups(tmp_path: Path) -> None:
    plan = tmp_path / "plan-demo.md"
    plan.write_text(
        """# Plan: Demo
Status: pending

## Goal
Ship demo.

# Spec
Terms: none

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Create module | low | cheap | Create `src/a.py` | - | 1 | V1 |
| T2 Create helper | low | cheap | Create `src/b.py` | - | 1 | V2 |
| T3 Wire app | medium | mid | Modify `src/main.py` | T1, T2 | 2 | V1-V2, V3 |
| T4 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-demo.md` | T1, T2, T3 | 3 | `python3 -I verify_plan.py docs/tasks/plan-demo.md` exits 0 or 1 |

## Checks
```verify
V1: pytest tests/test_a.py
V2: pytest tests/test_b.py
V3: pytest tests/test_main.py
```
""",
        encoding="utf-8",
    )
    parsed = hd.parse_plan(plan)
    assert parsed["checks"] == {
        "V1": "pytest tests/test_a.py",
        "V2": "pytest tests/test_b.py",
        "V3": "pytest tests/test_main.py",
    }
    assert [g["group"] for g in parsed["groups"]] == [1, 2]
    assert [t["id"] for t in parsed["groups"][0]["tasks"]] == ["T1", "T2"]
    assert parsed["groups"][1]["tasks"][0]["depends_on"] == ["T1", "T2"]
    assert parsed["groups"][1]["tasks"][0]["checks"] == ["V1", "V2", "V3"]
    assert parsed["verify_task"]["id"] == "T4"
    assert parsed["verify_task"]["is_verify"] is True


def test_parse_plan_legacy_spec_file_fallback(tmp_path: Path) -> None:
    plan = tmp_path / "plan-legacy.md"
    plan.write_text("# Plan: Legacy\n", encoding="utf-8")
    spec = tmp_path / "plan-legacy.spec.md"
    spec.write_text(
        """# Spec

| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Do thing | low | cheap | Modify `a.py` | - | 1 | V1 |

```verify
V1: echo ok
```
""",
        encoding="utf-8",
    )
    parsed = hd.parse_plan(plan)
    assert parsed["spec_source"] == str(spec)
    assert parsed["checks"] == {"V1": "echo ok"}
    assert len(parsed["groups"]) == 1
    assert parsed["groups"][0]["tasks"][0]["id"] == "T1"


def test_cli_launch_dry_run_resolves_tier(tmp_path: Path) -> None:
    cfg = tmp_path / "routing.json"
    hd.save_routing(
        {
            "planner": {"agent": "current"},
            "workers": {
                "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
            },
        },
        cfg,
    )
    res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "launch",
            "--dry-run",
            "--name",
            "demo-t1",
            "--cwd",
            str(tmp_path),
            "--tier",
            "cheap",
            "--task-id",
            "T1",
            "--prompt",
            "Say hi",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["dry_run"] is True
    assert out["agent"] == "opencode"
    assert out["model"] == "opencode-go/deepseek-v4.1-flash"
    assert out["tier"] == "cheap"
    assert out["prompt_inline"] is True
    assert "--label" in out["cmd"]
    assert "herdr-delegate.task=T1" in out["cmd"]
    assert out["cmd"][-5:] == ["mini", "-m", "opencode-go/deepseek-v4.1-flash", "-p", "Say hi"]


def test_build_agent_argv_read_only_and_custom_variants() -> None:
    oc_ro, oc_inline = hd.build_agent_argv(
        "opencode", model="opencode-go/deepseek-v4.1-flash", agent_bin="/bin/opencode", prompt="scan", read_only=True
    )
    assert oc_ro == ["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash", "--agent", "plan", "-p", "scan"]
    assert oc_inline is True

    cl_ro, _ = hd.build_agent_argv("claude", model="haiku", effort="low", agent_bin="/bin/claude", prompt="scan", read_only=True)
    assert cl_ro == ["/bin/claude", "--model", "haiku", "--effort", "low", "--tools", "Read,Grep,Glob", "scan"]

    agy_ro, _ = hd.build_agent_argv("agy", model="gemini-4-hydrogen-low", agent_bin="/bin/agy", prompt="scan", read_only=True)
    assert agy_ro == ["/bin/agy", "--model", "gemini-4-hydrogen-low", "--mode", "plan", "-i", "scan"]

    cdx_ro, _ = hd.build_agent_argv("codex", model="gpt-5", agent_bin="/bin/codex", prompt="scan", read_only=True)
    assert cdx_ro == ["/bin/codex", "--no-daemon", "--model", "gpt-5", "--sandbox", "read-only", "scan"]

    cust, cust_inline = hd.build_agent_argv("custom", custom_cmd=["my-agent", "--ro"])
    assert cust == ["my-agent", "--ro"]
    assert cust_inline is False


def test_cli_launch_explorer_fallback_and_slot_machine(tmp_path: Path) -> None:
    cfg = tmp_path / "routing.json"
    hd.save_routing(
        {
            "planner": {"agent": "current"},
            "workers": {
                "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "on": "gpu-box"},
            },
        },
        cfg,
    )
    res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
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
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["role"] == "explorer"
    assert out["read_only"] is True
    assert out["on"] == "gpu-box"
    assert out["terminal"] == "gpu-box/demo-exp-1"
    assert "--on" in out["cmd"] and "gpu-box" in out["cmd"]
    assert "--agent" in out["cmd"] and "plan" in out["cmd"]

    # Explicit explorer slot overrides cheap worker
    hd.save_routing(
        {
            "planner": {"agent": "current"},
            "explorer": {"agent": "custom", "cmd": ["my-exp", "--flag"]},
            "workers": {"cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"}},
        },
        cfg,
    )
    res2 = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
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
    assert res2.returncode == 0, res2.stderr
    out2 = json.loads(res2.stdout)
    assert out2["agent"] == "custom"
    assert out2["prompt_inline"] is False
    assert out2["cmd"][-2:] == ["my-exp", "--flag"]
