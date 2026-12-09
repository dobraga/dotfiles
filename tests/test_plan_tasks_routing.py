from __future__ import annotations

import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "plan-tasks" / "scripts"
SCRIPT_PATH = SCRIPTS / "plan_tasks.py"
sys.path.insert(0, str(SCRIPTS))
import plan_tasks as pt  # noqa: E402


def test_default_config_path_belongs_to_plan_tasks() -> None:
    assert pt.DEFAULT_CONFIG_PATH == Path.home() / ".config" / "plan-tasks" / "routing.json"


def test_save_and_load_routing_per_harness_v2(tmp_path: Path) -> None:
    cfg = tmp_path / "nested" / "routing.json"
    agy_profile = {
        "planner": {"agent": "agy", "model": "gemini-4-neon-high", "effort": "high"},
        "explorer": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
        "workers": {
            "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
            "mid": {"agent": "agy", "model": "gemini-4-argon", "effort": "medium"},
            "strong": {"agent": "agy", "model": "gemini-4-neon-high", "effort": "high"},
        },
    }
    claude_profile = {
        "planner": {"agent": "current", "model": "opus", "effort": "high"},
        "workers": {"cheap": {"agent": "claude", "model": "haiku", "effort": "low"}},
    }
    pt.save_routing(agy_profile, cfg, harness="agy")
    pt.save_routing(claude_profile, cfg, harness="claude")

    assert stat.S_IMODE(cfg.stat().st_mode) == 0o600
    assert pt.load_routing(cfg, "agy") == agy_profile
    assert pt.load_routing(cfg, "claude") == claude_profile
    assert pt.load_routing(cfg, "opencode") is None

    raw = json.loads(cfg.read_text(encoding="utf-8"))
    assert raw["version"] == 2
    assert sorted(raw["profiles"].keys()) == ["agy", "claude"]

    cfg.write_text(json.dumps(agy_profile), encoding="utf-8")
    assert pt.load_routing(cfg, "agy") is None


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
        pt.validate_profile(bad)


def test_analyze_delegation_native_vs_external() -> None:
    native = {
        "planner": {"agent": "current", "model": "opus"},
        "explorer": {"agent": "current", "model": "haiku"},
        "workers": {
            "cheap": {"agent": "current", "model": "haiku"},
            "strong": {"agent": "current", "model": "opus"},
        },
    }
    assert pt.analyze_delegation(native) == (False, [])

    mixed = {
        "planner": {"agent": "current", "model": "opus"},
        "explorer": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
        "workers": {
            "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
            "strong": {"agent": "current", "model": "opus"},
        },
    }
    assert pt.analyze_delegation(mixed) == (True, ["explorer", "workers.cheap"])


def test_discover_env_fast_path_and_with_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "routing.json"
    pt.save_routing(
        {
            "planner": {"agent": "agy", "model": "gemini-4-neon-high", "effort": "high"},
            "workers": {"cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"}},
        },
        cfg,
        harness="agy",
    )
    pt.save_routing(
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
    monkeypatch.setattr(pt.hd, "find_binary", lambda name: bins.get(name))
    monkeypatch.setenv("HC_TERMINAL_ID", "t58")

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError(f"should not run subprocess in fast-path: {a}")),
    )
    fast_agy = pt.discover_env(cfg, harness="agy")
    assert fast_agy["models_probed"] is False
    assert fast_agy["agents"]["opencode"]["models"] == []
    assert fast_agy["hc_templates"] == []

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd == ["/Users/test/.opencode/bin/opencode", "api", "model.list"]:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps(
                    {
                        "data": [
                            {
                                "providerID": "opencode-go",
                                "id": "deepseek-v4.1-flash",
                                "variants": [{"id": "low"}, {"id": "high"}, {"id": "max"}],
                            },
                            {
                                "providerID": "opencode-go",
                                "id": "glm-5.3-flash",
                                "variants": [{"id": "low"}, {"id": "high"}, {"id": "max"}],
                            },
                        ]
                    }
                ),
                stderr="",
            )
        if cmd == ["/usr/local/bin/claude", "--help"]:
            return subprocess.CompletedProcess(
                cmd, 0, stdout="  --effort <level> (low, medium, high, xhigh, max)\n", stderr=""
            )
        if cmd == ["/usr/local/bin/hc", "templates", "--json"]:
            return subprocess.CompletedProcess(
                cmd, 0, stdout=json.dumps({"templates": [{"name": "claude-chat"}]}), stderr=""
            )
        if cmd == ["/usr/local/bin/hc", "machine", "ls", "--json"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="[]", stderr="")
        raise AssertionError(f"unexpected cmd: {cmd}")

    monkeypatch.setattr(subprocess, "run", fake_run)
    env_agy = pt.discover_env(cfg, harness="agy", include_models=True)
    assert env_agy["models_probed"] is True
    assert env_agy["current_harness"] == "agy"
    assert env_agy["all_harnesses"] == ["agy", "claude"]
    assert env_agy["needs_delegate"] is True
    assert env_agy["external_slots"] == ["planner", "workers.cheap"]
    assert env_agy["agents"]["opencode"]["models"] == [
        "opencode-go/deepseek-v4.1-flash",
        "opencode-go/glm-5.3-flash",
    ]
    assert env_agy["hc_templates"] == ["claude-chat"]

    env_claude = pt.discover_env(cfg, harness="claude", include_models=True)
    assert env_claude["current_harness"] == "claude"
    assert env_claude["needs_delegate"] is False
    assert env_claude["external_slots"] == []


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
    parsed = pt.parse_plan(plan)
    assert parsed["checks"] == {"V1": "pytest tests/test_a.py", "V2": "pytest tests/test_main.py"}
    assert [g["group"] for g in parsed["groups"]] == [1, 2]
    assert parsed["verify_task"]["id"] == "T3"


def test_cli_launch_dry_run_resolves_harness_explorer_machine_and_warnings(tmp_path: Path) -> None:
    cfg = tmp_path / "routing.json"
    pt.save_routing(
        {
            "planner": {"agent": "agy", "model": "gemini-4-neon-high", "effort": "high"},
            "workers": {
                "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low", "on": "gpu-box"},
            },
        },
        cfg,
        harness="agy",
    )
    pt.save_routing(
        {
            "planner": {"agent": "current", "model": "opus", "effort": "medium"},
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
    assert out_agy["effort_applied"] is True
    assert "opencode-go/deepseek-v4.1-flash#low" in out_agy["cmd"]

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

    # Reject launching a 'current' slot via plan_tasks launch
    res_cur = subprocess.run(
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
            "--tier",
            "cheap",
            "--name",
            "cur-w",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    # In opencode profile above, workers.cheap is claude; planner is current
    assert res_cur.returncode == 0
    res_plan_cur = subprocess.run(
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
            "planner",
            "--name",
            "cur-p",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_plan_cur.returncode == 2
    assert "current" in json.loads(res_plan_cur.stderr)["error"]


def test_save_routing_warnings_and_capability_rejection(tmp_path: Path) -> None:
    cfg = tmp_path / "routing.json"
    distinct_profile = {
        "planner": {"agent": "agy", "model": "gemini-4-neon-high"},
        "explorer": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
        "workers": {
            "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
            "mid": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "high"},
            "strong": {"agent": "codex", "model": "gpt-5", "effort": "high"},
        },
    }
    res = subprocess.run(
        [sys.executable, "-I", str(SCRIPT_PATH), "--config", str(cfg), "--harness", "claude", "save-routing", json.dumps(distinct_profile)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout)["warnings"] == []

    dup_profile = {
        "planner": {"agent": "agy", "model": "gemini-4-neon-high"},
        "workers": {
            "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
            "mid": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
        },
    }
    dup_res = subprocess.run(
        [sys.executable, "-I", str(SCRIPT_PATH), "--config", str(cfg), "--harness", "claude", "save-routing", json.dumps(dup_profile)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert dup_res.returncode == 0, dup_res.stderr
    assert any("identical commands" in w for w in json.loads(dup_res.stdout)["warnings"])

    bad_profile = {
        "planner": {"agent": "current", "model": "opus", "effort": "medium"},
        "workers": {
            "cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "xhigh"},
        },
    }
    bad_res = subprocess.run(
        [sys.executable, "-I", str(SCRIPT_PATH), "--config", str(cfg), "--harness", "claude", "save-routing", json.dumps(bad_profile)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_res.returncode == 2
    assert "supported: low, high, max" in json.loads(bad_res.stderr)["error"]


def test_slice_task_extracts_matching_sections_and_writes_out(tmp_path: Path) -> None:
    plan = tmp_path / "plan-my-feature.md"
    plan.write_text(
        """# Plan: My Feature
Status: pending

# Spec
Terms: none

## Scope
Modifies `src/a.py` and `src/b.py`.

## Context
- E1 `src/a.py:10`: handles foo logic.
- E2 `src/b.py:20`: unrelated bar logic.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Update a.py | low | cheap | Modify `src/a.py` | - | 1 | V1 |
| T2 Update b.py | medium | mid | Modify `src/b.py` | T1 | 2 | V2 |
| T3 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-my-feature.md` | T1, T2 | 3 | `python3 -I verify_plan.py docs/tasks/plan-my-feature.md` exits 0 or 1 |

```verify
V1: pytest tests/test_a.py
V2: pytest tests/test_b.py
```

## Target text

### CODE_A: patch `src/a.py`
```python
def foo():
    return 1
```

### CODE_B: patch `src/b.py`
```python
def bar():
    return 2
```

## Task detail

### T1 Update a.py
Apply CODE_A using E1.

### T2 Update b.py
Apply CODE_B using E2.

## Tests
- T1: test foo returns 1 (happy path) and edge case None.
- T2: test bar returns 2.
""",
        encoding="utf-8",
    )
    out_prompt = tmp_path / "prompts" / "t1.prompt.md"
    res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "slice-task",
            str(plan),
            "T1",
            "--out",
            str(out_prompt),
            "--parent-hc-id",
            "t99",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert data["task_id"] == "T1"
    assert data["name"] == "my-feature-t1"
    assert data["prompt_file"] == str(out_prompt)
    prompt = out_prompt.read_text(encoding="utf-8")
    assert "Apply CODE_A using E1." in prompt
    assert "CODE_A" in prompt
    assert "CODE_B" not in prompt
    assert "E1 `src/a.py:10`" in prompt
    assert "E2 `src/b.py:20`" not in prompt
    assert "V1: pytest tests/test_a.py" in prompt
    assert "V2: pytest tests/test_b.py" not in prompt
    assert 'hc send t99 "Done (my-feature-t1)' in prompt

    bad = subprocess.run(
        [sys.executable, "-I", str(SCRIPT_PATH), "slice-task", str(plan), "T99"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad.returncode == 2
    assert "T99" in json.loads(bad.stderr)["error"]


def test_agy_rejects_current_agent_in_routing(tmp_path: Path) -> None:
    cfg = tmp_path / "routing.json"
    bad_profile = {
        "planner": {"agent": "current", "model": "gemini-4-neon-high", "effort": "high"},
        "workers": {"cheap": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"}},
    }
    with pytest.raises(ValueError, match="cannot be 'current' for harness 'agy'"):
        pt.validate_profile(bad_profile, harness="agy")
    with pytest.raises(ValueError, match="cannot be 'current' for harness 'agy'"):
        pt.save_routing(bad_profile, cfg, harness="agy")

    res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "agy",
            "save-routing",
            json.dumps(bad_profile),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 2
    err = json.loads(res.stderr)["error"]
    assert "current" in err and "agy" in err
