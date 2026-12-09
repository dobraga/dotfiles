from __future__ import annotations

import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "herdr-advisor" / "scripts"
SCRIPT_PATH = SCRIPTS / "herdr_advisor.py"
sys.path.insert(0, str(SCRIPTS))
import herdr_advisor as ha  # noqa: E402


def test_detect_harness_precedence(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in list(ha.os.environ.keys()):
        if k.startswith(("ANTIGRAVITY_", "CLAUDE_CODE_", "OPENCODE_", "CODEX_")) or k in (
            "CLAUDECODE",
            "OPENCODE",
            "HERDR_HARNESS",
            "HC_TERMINAL_ID",
        ):
            monkeypatch.delenv(k, raising=False)

    assert ha.detect_harness(cli_harness="opencode") == "opencode"
    monkeypatch.setenv("ANTIGRAVITY_AGENT", "1")
    assert ha.detect_harness() == "agy"
    monkeypatch.delenv("ANTIGRAVITY_AGENT")
    monkeypatch.setenv("OPENCODE", "1")
    assert ha.detect_harness() == "opencode"


def test_save_and_load_config_per_harness_v2(tmp_path: Path) -> None:
    cfg = tmp_path / "nested" / "config.json"
    oc_profile = {
        "advisor": {"agent": "claude", "model": "opus", "effort": "high"},
        "max_calls": 4,
        "mode": "manual",
    }
    cl_profile = {
        "advisor": {"agent": "agy", "model": "gemini-4-neon-high"},
        "max_calls": 3,
        "mode": "auto",
    }
    ha.save_config(oc_profile, cfg, harness="opencode")
    ha.save_config(cl_profile, cfg, harness="claude")

    assert stat.S_IMODE(cfg.stat().st_mode) == 0o600
    assert ha.load_config(cfg, "opencode") == oc_profile
    assert ha.load_config(cfg, "claude") == cl_profile
    assert ha.load_config(cfg, "agy") is None

    raw = json.loads(cfg.read_text(encoding="utf-8"))
    assert raw["version"] == 2
    assert sorted(raw["profiles"].keys()) == ["claude", "opencode"]

    # Non-v2 legacy file is cleanly ignored
    cfg.write_text(json.dumps(oc_profile), encoding="utf-8")
    assert ha.load_config(cfg, "opencode") is None


@pytest.mark.parametrize(
    "bad",
    [
        "not-a-dict",
        {},
        {"advisor": {"agent": "unknown", "model": "opus"}},
        {"advisor": {"agent": "claude", "model": ""}},
        {"advisor": {"agent": "claude", "model": "opus", "effort": "turbo"}},
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": 0},
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": 11},
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": True},
        {"advisor": {"agent": "claude", "model": "opus"}, "mode": "always"},
    ],
)
def test_validate_config_rejects_invalid_inputs(bad: object) -> None:
    with pytest.raises(ValueError):
        ha.validate_config(bad)


def test_list_agy_models_and_discover_env_per_harness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "config.json"
    ha.save_config({"advisor": {"agent": "agy", "model": "gemini-4-neon-high"}}, cfg, harness="claude")
    ha.save_config({"advisor": {"agent": "claude", "model": "opus", "effort": "high"}}, cfg, harness="opencode")

    bins = {
        "hc": "/usr/local/bin/hc",
        "claude": "/usr/local/bin/claude",
        "agy": "/usr/local/bin/agy",
        "opencode": "/Users/test/.opencode/bin/opencode",
        "codex": None,
    }
    monkeypatch.setattr(ha, "find_binary", lambda name: bins.get(name))
    monkeypatch.setattr(ha.hd, "find_binary", lambda name: bins.get(name))
    monkeypatch.setenv("HC_TERMINAL_ID", "t58")

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd == ["/usr/local/bin/agy", "models"]:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout="Fetching available models...\ngemini-4-neon-high\tGemini 4 Neon (High)\nclaude-opus-5-5-high\tClaude Opus 5.5 (High)\n",
                stderr="",
            )
        if cmd == ["/usr/local/bin/agy", "--help"]:
            return subprocess.CompletedProcess(
                cmd, 0, stdout="  --effort   Reasoning effort (none|low|medium|high|xhigh|max)\n", stderr=""
            )
        if cmd == ["/usr/local/bin/claude", "--help"]:
            return subprocess.CompletedProcess(
                cmd, 0, stdout="  --effort <level> (low, medium, high, xhigh, max)\n", stderr=""
            )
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
                            }
                        ]
                    }
                ),
                stderr="",
            )
        if cmd == ["/usr/local/bin/hc", "templates", "--json"]:
            return subprocess.CompletedProcess(
                cmd, 0, stdout=json.dumps({"templates": []}), stderr=""
            )
        if cmd == ["/usr/local/bin/hc", "machine", "ls", "--json"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="[]", stderr="")
        raise AssertionError(f"unexpected cmd: {cmd}")

    # Fast-path when saved_config exists: zero model subprocesses called
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError(f"should not run subprocess in fast-path: {a}")),
    )
    fast = ha.discover_env(cfg, harness="claude")
    assert fast["models_probed"] is False
    assert fast["agents"]["agy"]["models"] == []
    assert fast["agents"]["codex"]["supports_effort"] is True
    assert fast["agents"]["opencode"]["supports_effort"] is True
    assert fast["agents"]["opencode"]["model_efforts"] == {}
    assert fast["agents"]["claude"]["efforts"] == ["low", "medium", "high", "xhigh", "max"]

    monkeypatch.setattr(subprocess, "run", fake_run)
    env = ha.discover_env(cfg, harness="claude", include_models=True)
    assert env["models_probed"] is True
    assert env["current_harness"] == "claude"
    assert env["all_harnesses"] == ["claude", "opencode"]
    assert env["saved_config"]["advisor"]["model"] == "gemini-4-neon-high"
    assert env["agents"]["agy"]["models"] == [
        {"id": "gemini-4-neon-high", "label": "Gemini 4 Neon (High)"},
        {"id": "claude-opus-5-5-high", "label": "Claude Opus 5.5 (High)"},
    ]
    assert env["agents"]["agy"]["efforts"] == ["none", "low", "medium", "high", "xhigh", "max"]
    assert env["agents"]["opencode"]["efforts"] == ["low", "high", "max"]
    assert env["agents"]["opencode"]["model_efforts"] == {
        "opencode-go/deepseek-v4.1-flash": ["low", "high", "max"]
    }


def test_build_advisor_argv_read_only_flags() -> None:
    cl = ha.build_advisor_argv("claude", "opus", effort="high", agent_bin="/bin/claude")
    assert cl[:6] == ["/bin/claude", "--model", "opus", "--effort", "high", "--tools"]
    assert cl[6] == "Read,Grep,Glob"
    assert cl[7] == "--append-system-prompt"

    ag = ha.build_advisor_argv("agy", "gemini-4-neon-high", effort="high", agent_bin="/bin/agy")
    assert ag == ["/bin/agy", "--model", "gemini-4-neon-high", "--effort", "high", "--mode", "accept-edits"]

    oc = ha.build_advisor_argv("opencode", "opencode-go/glm-5.3-flash", effort="max", agent_bin="/bin/opencode")
    assert oc == ["/bin/opencode", "mini", "-m", "opencode-go/glm-5.3-flash#max"]

    oc_pre = ha.build_advisor_argv("opencode", "opencode-go/glm-5.3-flash#high", effort="low", agent_bin="/bin/opencode")
    assert oc_pre == ["/bin/opencode", "mini", "-m", "opencode-go/glm-5.3-flash#high"]

    cdx = ha.build_advisor_argv("codex", "gpt-5", effort="high", agent_bin="/bin/codex")
    assert cdx == [
        "/bin/codex",
        "--no-daemon",
        "--model",
        "gpt-5",
        "-c",
        "model_reasoning_effort=high",
        "--sandbox",
        "read-only",
    ]

    cust = ha.build_advisor_argv("custom", custom_cmd=["my-advisor", "--ro"])
    assert cust == ["my-advisor", "--ro"]

    with pytest.raises(ValueError):
        ha.build_advisor_argv("unknown", "x")
    with pytest.raises(ValueError):
        ha.build_advisor_argv("claude", "")


def test_check_brief_enforces_non_empty_and_line_cap() -> None:
    with pytest.raises(ValueError):
        ha.check_brief("   \n  ")
    too_long = "\n".join(f"line {i}" for i in range(ha.MAX_BRIEF_LINES + 1))
    with pytest.raises(ValueError):
        ha.check_brief(too_long)
    assert ha.check_brief("  Goal: test\nQuestion: ok?  ") == "Goal: test\nQuestion: ok?"


def test_cli_consult_dry_run_per_harness_and_call_cap(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus", "effort": "high"}, "max_calls": 2},
        cfg,
        harness="opencode",
    )
    ha.save_config(
        {"advisor": {"agent": "custom", "cmd": ["my-adv", "--ro"], "on": "gpu-box"}, "max_calls": 2},
        cfg,
        harness="claude",
    )

    res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "opencode",
            "consult",
            "--dry-run",
            "--name",
            "adv-demo",
            "--cwd",
            str(tmp_path),
            "--state-dir",
            str(state_dir),
            "--brief",
            "Question: should we use approach A?",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["harness"] == "opencode"
    assert out["call"] == 1
    assert "Read,Grep,Glob" in out["cmd"]

    res_cl = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "consult",
            "--dry-run",
            "--name",
            "adv-remote",
            "--cwd",
            str(tmp_path),
            "--state-dir",
            str(state_dir),
            "--brief",
            "Question: remote?",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_cl.returncode == 0, res_cl.stderr
    out_cl = json.loads(res_cl.stdout)
    assert out_cl["harness"] == "claude"
    assert out_cl["on"] == "gpu-box"
    assert out_cl["terminal"] == "gpu-box/adv-remote"

    # Simulate call cap reached
    ha._save_state(ha.state_path_for("adv-demo", state_dir=state_dir), {"calls": 2})
    blocked = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "opencode",
            "consult",
            "--dry-run",
            "--name",
            "adv-demo",
            "--cwd",
            str(tmp_path),
            "--state-dir",
            str(state_dir),
            "--brief",
            "Question: one more?",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert blocked.returncode == 3
    assert "call cap reached" in blocked.stderr


def test_close_cleans_up_hc_and_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    state_dir = tmp_path / "state"
    st = ha.state_path_for("adv-x", state_dir=state_dir)
    ha._save_state(st, {"calls": 1, "address": "t99"})

    calls: list[list[str]] = []
    monkeypatch.setattr(ha, "find_binary", lambda name: "/usr/local/bin/hc" if name == "hc" else None)

    def fake_run_json(cmd: list[str], timeout: int = 60):
        calls.append(cmd)
        return 0, None, "", ""

    monkeypatch.setattr(ha, "_run_json_cmd", fake_run_json)
    rc = ha.main(["close", "--name", "adv-x", "--state-dir", str(state_dir)])
    assert rc == 0
    assert calls == [["/usr/local/bin/hc", "kill", "adv-x"], ["/usr/local/bin/hc", "rm", "adv-x"]]
    assert not st.exists()


def test_advisor_rejects_unsupported_effort_on_save_and_consult(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"

    bad_cl = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "opencode",
            "save-config",
            json.dumps({"advisor": {"agent": "claude", "model": "opus", "effort": "none"}}),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_cl.returncode == 2
    assert "not supported by claude" in json.loads(bad_cl.stderr)["error"]

    bad_oc = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "consult",
            "--dry-run",
            "--agent",
            "opencode",
            "--model",
            "opencode-go/deepseek-v4.1-flash",
            "--effort",
            "xhigh",
            "--brief",
            "Question: test?",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_oc.returncode == 2
    assert "supported: low, high, max" in json.loads(bad_oc.stderr)["error"]
