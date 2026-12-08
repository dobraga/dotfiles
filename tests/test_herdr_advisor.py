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


def test_validate_and_save_config_round_trip(tmp_path: Path) -> None:
    cfg = tmp_path / "nested" / "config.json"
    payload = {
        "advisor": {"agent": "claude", "model": "opus", "effort": "high"},
        "max_calls": 4,
        "mode": "manual",
    }
    saved = ha.save_config(payload, cfg)
    assert saved == cfg
    assert stat.S_IMODE(cfg.stat().st_mode) == 0o600
    assert ha.load_config(cfg) == payload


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
        ha.validate_config(bad)  # type: ignore[arg-type]


def test_list_agy_models_and_discover_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "config.json"
    ha.save_config({"advisor": {"agent": "agy", "model": "gemini-4-neon-high"}}, cfg)

    bins = {
        "hc": "/usr/local/bin/hc",
        "claude": "/usr/local/bin/claude",
        "agy": "/usr/local/bin/agy",
        "opencode": "/Users/test/.opencode/bin/opencode",
    }
    monkeypatch.setattr(ha, "find_binary", lambda name: bins.get(name))
    monkeypatch.setenv("HC_TERMINAL_ID", "t58")

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd == ["/usr/local/bin/agy", "models"]:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout="Fetching available models...\ngemini-4-neon-high\tGemini 4 Neon (High)\nclaude-opus-5-5-high\tClaude Opus 5.5 (High)\n",
                stderr="",
            )
        if cmd == ["/Users/test/.opencode/bin/opencode", "models"]:
            return subprocess.CompletedProcess(
                cmd, 0, stdout="opencode-go/deepseek-v4.1-flash\n", stderr=""
            )
        if cmd == ["/usr/local/bin/hc", "machine", "ls", "--json"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="[]", stderr="")
        raise AssertionError(f"unexpected cmd: {cmd}")

    monkeypatch.setattr(subprocess, "run", fake_run)
    env = ha.discover_env(cfg)
    assert env["hc_available"] is True
    assert env["hc_terminal_id"] == "t58"
    assert env["agents"]["agy"]["models"] == [
        {"id": "gemini-4-neon-high", "label": "Gemini 4 Neon (High)"},
        {"id": "claude-opus-5-5-high", "label": "Claude Opus 5.5 (High)"},
    ]
    assert env["agents"]["opencode"]["models"] == ["opencode-go/deepseek-v4.1-flash"]
    assert env["saved_config"]["max_calls"] == 3
    assert env["saved_config"]["mode"] == "auto"


def test_build_advisor_argv_read_only_flags() -> None:
    cl = ha.build_advisor_argv("claude", "opus", effort="high", agent_bin="/bin/claude")
    assert cl[:6] == ["/bin/claude", "--model", "opus", "--effort", "high", "--tools"]
    assert cl[6] == "Read,Grep,Glob"
    assert cl[7] == "--append-system-prompt"

    ag = ha.build_advisor_argv("agy", "gemini-4-neon-high", agent_bin="/bin/agy")
    assert ag == ["/bin/agy", "--model", "gemini-4-neon-high", "--mode", "plan"]

    oc = ha.build_advisor_argv("opencode", "opencode-go/glm-5.3-flash", agent_bin="/bin/opencode")
    assert oc == ["/bin/opencode", "mini", "-m", "opencode-go/glm-5.3-flash", "--agent", "plan"]

    cdx = ha.build_advisor_argv("codex", "gpt-5", agent_bin="/bin/codex")
    assert cdx == ["/bin/codex", "--no-daemon", "--model", "gpt-5", "--sandbox", "read-only"]

    cust = ha.build_advisor_argv("custom", custom_cmd=["my-advisor", "--ro"])
    assert cust == ["my-advisor", "--ro"]

    with pytest.raises(ValueError):
        ha.build_advisor_argv("unknown", "x")
    with pytest.raises(ValueError):
        ha.build_advisor_argv("claude", "")


def test_advisor_custom_config_and_remote_machine_dry_run(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    ha.save_config(
        {"advisor": {"agent": "custom", "cmd": ["my-advisor", "--ro"], "on": "gpu-box"}, "max_calls": 2},
        cfg,
    )
    res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "consult",
            "--dry-run",
            "--name",
            "adv-remote",
            "--cwd",
            str(tmp_path),
            "--state-dir",
            str(tmp_path / "state"),
            "--brief",
            "Question: check remote?",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["on"] == "gpu-box"
    assert out["terminal"] == "gpu-box/adv-remote"
    assert "--on" in out["cmd"] and "gpu-box" in out["cmd"]
    assert out["cmd"][-2:] == ["my-advisor", "--ro"]


def test_check_brief_enforces_non_empty_and_line_cap() -> None:
    with pytest.raises(ValueError):
        ha.check_brief("   \n  ")
    too_long = "\n".join(f"line {i}" for i in range(ha.MAX_BRIEF_LINES + 1))
    with pytest.raises(ValueError):
        ha.check_brief(too_long)
    assert ha.check_brief("  Goal: test\nQuestion: ok?  ") == "Goal: test\nQuestion: ok?"


def test_cli_consult_dry_run_and_call_cap(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus", "effort": "high"}, "max_calls": 2},
        cfg,
    )

    res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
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
    assert out["dry_run"] is True
    assert out["call"] == 1
    assert out["max_calls"] == 2
    assert "Read,Grep,Glob" in out["cmd"]

    # Simulate call cap reached
    ha._save_state(ha.state_path_for("adv-demo", state_dir=state_dir), {"calls": 2})
    blocked = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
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

    forced = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "consult",
            "--dry-run",
            "--force-over-cap",
            "--name",
            "adv-demo",
            "--cwd",
            str(tmp_path),
            "--state-dir",
            str(state_dir),
            "--brief",
            "Question: forced?",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert forced.returncode == 0, forced.stderr
    assert json.loads(forced.stdout)["call"] == 3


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
