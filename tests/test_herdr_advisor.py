from __future__ import annotations

import json
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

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


def _block(call: int, body: list[str]) -> str:
    return "\n".join([f"<<<ADVISOR {call}>>>", *body, f"<<<END {call}>>>"])


class FakeHc:
    """Route mocked hc commands without touching a live terminal."""

    def __init__(
        self,
        *,
        live: bool = False,
        address: str = "t1",
        run_code: int = 0,
        wait_code: int = 0,
        send_code: int = 0,
        screens: list[str] | None = None,
    ) -> None:
        self.live = live
        self.address = address
        self.run_code = run_code
        self.wait_code = wait_code
        self.send_code = send_code
        self.screens = screens or []
        self.calls: list[list[str]] = []
        self.reads = 0

    def __call__(self, cmd: list[str], timeout: int = 60) -> tuple[int, Any, str, str]:
        self.calls.append(list(cmd))
        sub = cmd[1] if len(cmd) > 1 else ""
        if sub == "get":
            info = {"state": "live", "address": self.address} if self.live else {"state": "dead"}
            return (0 if self.live else 1), info, json.dumps(info), ""
        if sub == "run":
            if self.run_code != 0:
                return self.run_code, None, "", "run failed"
            return 0, {"address": self.address}, json.dumps({"address": self.address}), ""
        if sub == "wait":
            return self.wait_code, {}, "", ""
        if sub == "send":
            return self.send_code, {}, "", ""
        if sub == "read":
            self.reads += 1
            idx = min(self.reads - 1, len(self.screens) - 1) if self.screens else -1
            screen = self.screens[idx] if idx >= 0 else ""
            return 0, None, screen, ""
        if sub in ("kill", "rm"):
            return 1, None, "", "no terminal"
        raise AssertionError(f"unexpected hc command: {cmd}")

    def find(self, sub: str) -> list[list[str]]:
        return [cmd for cmd in self.calls if len(cmd) > 1 and cmd[1] == sub]


def _patch_hc(
    monkeypatch: pytest.MonkeyPatch, fake: FakeHc, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        ha, "find_binary", lambda name: "/usr/local/bin/hc" if name == "hc" else f"/bin/{name}"
    )
    monkeypatch.setattr(ha.hd, "find_binary", lambda name: None)
    monkeypatch.setattr(ha, "_run_json_cmd", fake)
    monkeypatch.setattr(ha, "_sleep", lambda _seconds: None)
    # Keep the legacy state lookup out of the real /tmp during tests.
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path / "legacy-tmp"))


def _consult_argv(
    cfg: Path, state_dir: Path, *extra: str, brief: str | None = "Question: ok?"
) -> list[str]:
    argv = [
        "--config",
        str(cfg),
        "--harness",
        "claude",
        "consult",
        "--name",
        "adv",
        "--cwd",
        str(state_dir),
        "--state-dir",
        str(state_dir),
        *extra,
    ]
    if brief is not None:
        argv.extend(["--brief", brief])
    return argv


def _read_json_out(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    return json.loads(capsys.readouterr().out)


def test_build_advisor_argv_strict_read_only() -> None:
    cl = ha.build_advisor_argv("claude", "opus", effort="high", agent_bin="/bin/claude")
    assert cl == [
        "/bin/claude",
        "--model",
        "opus",
        "--effort",
        "high",
        "--tools",
        "Read,Grep,Glob",
        "--append-system-prompt",
        ha.ADVISOR_SYSTEM_PROMPT,
    ]
    assert "<<<ADVISOR <call>>>" in cl[8]
    assert "<<<END <call>>>" in cl[8]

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

    # Manual M1 failed: AGY plan mode ends in a plan-approval dialog and cannot
    # serve as a read-only answering advisor, so it is refused (D2/D18).
    with pytest.raises(ValueError, match="agy advisor cannot be made read-only"):
        ha.build_advisor_argv("agy", "gemini-4-neon-high", effort="high", agent_bin="/bin/agy")
    with pytest.raises(ValueError, match="agy advisor cannot be made read-only"):
        ha.build_advisor_argv("agy")

    oc = ha.build_advisor_argv(
        "opencode", "opencode-go/glm-5.3-flash", effort="max", agent_bin="/bin/opencode"
    )
    assert oc[0] == "env"
    assert oc[1].startswith("OPENCODE_CONFIG_CONTENT=")
    assert json.loads(oc[1].split("=", 1)[1]) == {
        "agent": {
            "herdr-advisor": {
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
    assert oc[2:] == [
        "/bin/opencode",
        "mini",
        "--standalone",
        "--agent",
        "herdr-advisor",
        "-m",
        "opencode-go/glm-5.3-flash#max",
    ]

    # A model already carrying a variant keeps it and ignores the effort flag.
    oc_pre = ha.build_advisor_argv(
        "opencode",
        "opencode-go/glm-5.3-flash#high",
        effort="low",
        agent_bin="/bin/opencode",
    )
    assert oc_pre[2:] == [
        "/bin/opencode",
        "mini",
        "--standalone",
        "--agent",
        "herdr-advisor",
        "-m",
        "opencode-go/glm-5.3-flash#high",
    ]

    with pytest.raises(ValueError):
        ha.build_advisor_argv("unknown", "x")
    with pytest.raises(ValueError):
        ha.build_advisor_argv("claude", "")


def test_custom_advisor_fails_closed_without_opt_in(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="allow_writable"):
        ha.build_advisor_argv("custom", custom_cmd=["my-adv", "--ro"])
    assert ha.build_advisor_argv(
        "custom", custom_cmd=["my-adv", "--ro"], allow_writable=True
    ) == ["my-adv", "--ro"]

    cfg = tmp_path / "config.json"
    with pytest.raises(ValueError, match="only valid when agent is 'custom'"):
        ha.validate_config(
            {"advisor": {"agent": "claude", "model": "opus", "allow_writable": True}}
        )
    with pytest.raises(ValueError, match="must be a boolean"):
        ha.validate_config(
            {"advisor": {"agent": "custom", "cmd": ["my-adv"], "allow_writable": "yes"}}
        )

    ha.save_config(
        {"advisor": {"agent": "custom", "cmd": ["my-adv"], "allow_writable": True}},
        cfg,
        harness="claude",
    )
    profile = ha.load_config(cfg, "claude")
    assert profile is not None
    assert profile["advisor"]["allow_writable"] is True

    # The flag is ignored for a non-custom agent: it stays strictly read-only.
    cl = ha.build_advisor_argv(
        "claude", "opus", effort="high", agent_bin="/bin/claude", allow_writable=True
    )
    assert cl[cl.index("--tools") + 1] == "Read,Grep,Glob"


def test_no_advisor_argv_contains_accept_edits() -> None:
    argvs = [
        ha.build_advisor_argv("claude", "opus", effort="high", agent_bin="/bin/claude"),
        ha.build_advisor_argv("codex", "gpt-5", agent_bin="/bin/codex"),
        ha.build_advisor_argv(
            "opencode", "opencode-go/glm-5.3-flash", agent_bin="/bin/opencode"
        ),
        ha.build_advisor_argv("custom", custom_cmd=["my-adv"], allow_writable=True),
    ]
    for argv in argvs:
        assert "accept-edits" not in argv
        assert "accept-edits" not in " ".join(argv)
    with pytest.raises(ValueError, match="agy advisor cannot be made read-only"):
        ha.build_advisor_argv("agy", "gemini-4-neon-high", agent_bin="/bin/agy")


def test_check_brief_enforces_non_empty_and_line_cap() -> None:
    assert ha.MAX_BRIEF_LINES == 150
    with pytest.raises(ValueError):
        ha.check_brief("   \n  ")
    at_cap = "\n".join(f"line {i}" for i in range(ha.MAX_BRIEF_LINES))
    assert ha.check_brief(at_cap) == at_cap
    too_long = "\n".join(f"line {i}" for i in range(ha.MAX_BRIEF_LINES + 1))
    with pytest.raises(ValueError, match="max 150"):
        ha.check_brief(too_long)
    assert ha.check_brief("  Goal: test\nQuestion: ok?  ") == "Goal: test\nQuestion: ok?"


def test_evidence_pack_caps_and_header(tmp_path: Path) -> None:
    diff = tmp_path / "change.diff"
    log = tmp_path / "pytest.log"
    diff.write_text("diff --git a/x b/x\n+added line\n-removed line", encoding="utf-8")
    log.write_text("FAILED tests/test_x.py::test_y\nE   assert 1 == 2", encoding="utf-8")

    payload = ha.build_payload("Question: review this?", [str(diff), str(log)])
    assert payload.startswith("Question: review this?")
    assert payload.index("## Evidence pack") < payload.index("### change.diff")
    assert payload.index("### change.diff") < payload.index("+added line")
    assert payload.index("+added line") < payload.index("### pytest.log")
    assert "FAILED tests/test_x.py::test_y" in payload

    # No evidence files: the payload is just the brief.
    assert ha.build_payload("Question: plain?", []) == "Question: plain?"

    # 101 evidence lines summed across files is over the cap (headers excluded).
    assert ha.MAX_EVIDENCE_LINES == 100
    first = tmp_path / "a.txt"
    second = tmp_path / "b.txt"
    first.write_text("\n".join(f"a{i}" for i in range(60)), encoding="utf-8")
    second.write_text("\n".join(f"b{i}" for i in range(41)), encoding="utf-8")
    with pytest.raises(ValueError, match="max 100"):
        ha.build_payload("Question: ok?", [str(first), str(second)])

    # 261 payload lines is over the total cap: 150 brief + 100 evidence + headers/blanks.
    assert ha.MAX_TOTAL_LINES == 260
    parts: list[str] = []
    for idx in range(5):
        part = tmp_path / f"part{idx}.txt"
        part.write_text("\n".join(f"p{idx}-{i}" for i in range(20)), encoding="utf-8")
        parts.append(str(part))
    brief = "\n".join(f"line {i}" for i in range(ha.MAX_BRIEF_LINES))
    with pytest.raises(ValueError, match="max 260"):
        ha.build_payload(brief, parts)

    # A missing evidence file names the file instead of silently skipping it.
    with pytest.raises(ValueError, match="missing.txt"):
        ha.build_payload("Question: ok?", [str(tmp_path / "missing.txt")])


def test_model_rank_unknown_is_none() -> None:
    assert ha.model_rank("claude", None) is None
    assert ha.model_rank("claude", "") is None
    assert ha.model_rank("codex", "gpt-5") is None
    assert ha.model_rank("opencode", "opencode-go/deepseek-v4.1-flash") is None
    assert ha.model_rank("claude", "claude-fable-5") == ("anthropic", 4)
    assert ha.model_rank("claude", "claude-opus-5.5") == ("anthropic", 3)
    assert ha.model_rank("claude", "claude-sonnet-5.5") == ("anthropic", 2)
    assert ha.model_rank("claude", "claude-haiku-5.5") == ("anthropic", 1)
    assert ha.model_rank("agy", "gemini-4-neon-high") == ("agy", 3)
    assert ha.model_rank("agy", "gemini-4-argon-low") == ("agy", 2)
    assert ha.model_rank("agy", "gemini-4-hydrogen") == ("agy", 1)
    # Family comes from the model name, not the harness that runs it.
    assert ha.model_rank("agy", "claude-opus-5-5-high") == ("anthropic", 3)


def test_pairing_guard_warns_weaker_unless_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "claude-haiku-5.5"}, "max_calls": 3},
        cfg,
        harness="claude",
    )
    monkeypatch.setattr(ha, "validate_advisor_effort", lambda *a, **kw: None)

    assert ha.main(_consult_argv(cfg, state_dir, "--dry-run", "--driver-model", "opus")) == 0
    out = _read_json_out(capsys)
    assert len(out["warnings"]) == 1
    assert "weaker than driver" in out["warnings"][0]

    # --allow-weaker suppresses the warning.
    assert (
        ha.main(
            _consult_argv(
                cfg, state_dir, "--dry-run", "--driver-model", "opus", "--allow-weaker"
            )
        )
        == 0
    )
    assert _read_json_out(capsys)["warnings"] == []

    # HERDR_ADVISOR_DRIVER_MODEL is the fallback source for the driver model.
    monkeypatch.setenv("HERDR_ADVISOR_DRIVER_MODEL", "claude-opus-5.5")
    assert ha.main(_consult_argv(cfg, state_dir, "--dry-run")) == 0
    assert "weaker than driver" in _read_json_out(capsys)["warnings"][0]
    monkeypatch.delenv("HERDR_ADVISOR_DRIVER_MODEL")

    # Equal rank inside the family is fine.
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "claude-sonnet-5.5"}},
        cfg,
        harness="claude",
    )
    assert (
        ha.main(
            _consult_argv(
                cfg, state_dir, "--dry-run", "--driver-model", "claude-sonnet-4.5"
            )
        )
        == 0
    )
    assert _read_json_out(capsys)["warnings"] == []

    # Cross-family pairs are unranked against each other and stay quiet.
    # (agy cannot be used here: M1 failed, so the advisor refuses AGY.)
    ha.save_config(
        {"advisor": {"agent": "codex", "model": "gpt-5"}},
        cfg,
        harness="claude",
    )
    assert (
        ha.main(
            _consult_argv(
                cfg, state_dir, "--dry-run", "--driver-model", "claude-opus-5.5"
            )
        )
        == 0
    )
    assert _read_json_out(capsys)["warnings"] == []

    # save-config warns with a driver model and recommends one without it.
    save_argv = ["--config", str(cfg), "--harness", "claude", "save-config"]
    weak_json = json.dumps({"advisor": {"agent": "claude", "model": "claude-haiku-5.5"}})
    assert ha.main([*save_argv, weak_json, "--driver-model", "opus"]) == 0
    saved = _read_json_out(capsys)
    assert "weaker than driver" in saved["warnings"][0]
    assert "recommend" not in saved

    assert ha.main([*save_argv, weak_json]) == 0
    saved = _read_json_out(capsys)
    assert "warnings" not in saved
    assert saved["recommend"] == "pick an advisor stronger than your driver"


def test_cli_consult_dry_run_per_harness_and_call_cap(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus", "effort": "high"}, "max_calls": 2},
        cfg,
        harness="opencode",
    )
    ha.save_config(
        {
            "advisor": {
                "agent": "custom",
                "cmd": ["my-adv", "--ro"],
                "on": "gpu-box",
                "allow_writable": True,
            },
            "max_calls": 2,
        },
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
    assert out["read_only"] is True
    assert out["forced"] is False
    assert "Read,Grep,Glob" in out["cmd"]
    assert "status" not in out
    assert "advice_path" not in out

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
    assert out_cl["read_only"] is False
    assert out_cl["cmd"][-2:] == ["my-adv", "--ro"]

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
    name_dir = state_dir / "adv-x"
    (name_dir / "calls").mkdir(parents=True)
    (name_dir / "calls" / "1.md").write_text("status: reviewed verdict: proceed\n", encoding="utf-8")
    (name_dir / "marks.jsonl").write_text('{"kind": "consulted"}\n', encoding="utf-8")

    calls: list[list[str]] = []
    monkeypatch.setattr(ha, "find_binary", lambda name: "/usr/local/bin/hc" if name == "hc" else None)

    def fake_run_json(cmd: list[str], timeout: int = 60):
        calls.append(cmd)
        return 0, None, "", ""

    monkeypatch.setattr(ha, "_run_json_cmd", fake_run_json)
    rc = ha.main(["close", "--name", "adv-x", "--state-dir", str(state_dir), "--purge"])
    assert rc == 0
    assert calls == [["/usr/local/bin/hc", "kill", "adv-x"], ["/usr/local/bin/hc", "rm", "adv-x"]]
    assert not st.exists()
    assert not name_dir.exists()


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


@pytest.mark.parametrize(
    ("screen", "call", "status", "verdict", "advice_contains"),
    [
        (_block(1, ["Use A.", "status: reviewed", "verdict: proceed"]), 1, "reviewed", "proceed", "Use A."),
        (_block(1, ["Need the diff.", "status: declined"]), 1, "declined", None, "Need the diff."),
        (_block(1, ["Use A.", "status: reviewed"]), 1, "unparsed", None, "Use A."),
        ("no block here\nsecond line", 1, "unparsed", None, "no block here"),
        (
            "│ <<<ADVISOR 2>>>\n│ Use B.\n│ status: reviewed\n│ verdict: revise\n│ <<<END 2>>>",
            2,
            "reviewed",
            "revise",
            "Use B.",
        ),
    ],
)
def test_extract_advice_statuses(
    screen: str,
    call: int,
    status: str,
    verdict: str | None,
    advice_contains: str,
) -> None:
    parsed = ha.extract_advice(screen, call)
    assert parsed["status"] == status
    assert parsed["verdict"] == verdict
    assert advice_contains in parsed["advice"]


def test_extract_advice_ignores_echoed_prompt() -> None:
    header = ha.wrap_brief("Question: ok?", 1, 3, "claude").split("\n\n", 1)[0]
    assert "Question" not in header
    real = _block(1, ["Real advice.", "status: reviewed", "verdict: proceed"])

    parsed = ha.extract_advice(f"{header}\nsome output\n{real}", 1)
    assert parsed["status"] == "reviewed"
    assert parsed["advice"] == "Real advice."
    assert parsed["verdict"] == "proceed"

    alone = ha.extract_advice(header, 1)
    assert alone["status"] == "unparsed"
    assert header in alone["advice"]


def test_extract_advice_ignores_other_call_block() -> None:
    other = _block(2, ["Advice for two.", "status: reviewed", "verdict: proceed"])
    parsed = ha.extract_advice(other, 1)
    assert parsed["status"] == "unparsed"
    assert parsed["verdict"] is None

    mixed = _block(1, ["Advice for one.", "status: reviewed", "verdict: revise"]) + "\n" + other
    parsed_mixed = ha.extract_advice(mixed, 1)
    assert parsed_mixed["status"] == "reviewed"
    assert parsed_mixed["advice"] == "Advice for one."
    assert parsed_mixed["verdict"] == "revise"


@pytest.mark.parametrize(
    "body",
    [
        ["Advice only."],
        ["Advice only.", "status: maybe"],
        ["Advice only.", "status: reviewed"],
        ["Advice only.", "status: reviewed", "verdict: maybe"],
    ],
)
def test_extract_advice_closed_block_without_status_is_unparsed(body: list[str]) -> None:
    parsed = ha.extract_advice(_block(1, body), 1)
    assert parsed["status"] == "unparsed"
    assert parsed["verdict"] is None

    declined = ha.extract_advice(
        _block(1, ["Missing context.", "status: declined", "verdict: proceed"]), 1
    )
    assert declined == {"status": "declined", "advice": "Missing context.", "verdict": None}


def test_consult_captures_advice_and_saves_call_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": 3},
        cfg,
        harness="claude",
    )
    screen = _block(1, ["Use approach A.", "status: reviewed", "verdict: proceed"])
    fake = FakeHc(live=False, address="t7", screens=[screen])
    _patch_hc(monkeypatch, fake, tmp_path)

    rc = ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "3"))
    assert rc == 0
    out = _read_json_out(capsys)
    assert out["status"] == "reviewed"
    assert out["verdict"] == "proceed"
    assert out["advice"] == "Use approach A."
    assert out["reason"] is None
    assert out["call"] == 1
    assert out["reused"] is False
    assert out["read_only"] is True
    assert out["terminal"] == "adv"
    assert "Use approach A." in out["screen_tail"]
    sends = fake.find("send")
    assert len(sends) == 1
    assert "--wait" in sends[0]

    call_file = state_dir / "adv" / "calls" / "1.md"
    assert out["advice_path"] == str(call_file)
    assert call_file.is_file()
    assert stat.S_IMODE(call_file.stat().st_mode) == 0o600
    content = call_file.read_text(encoding="utf-8")
    assert content.startswith("status: reviewed verdict: proceed\n")
    assert "Use approach A." in content

    state = json.loads(
        ha.state_path_for("adv", state_dir=state_dir).read_text(encoding="utf-8")
    )
    assert state["calls"] == 1
    assert state["attempts"] == [{"call": 1, "forced": False}]
    assert state["pending"] is None

    marks_path = state_dir / "adv" / "marks.jsonl"
    marks = [json.loads(line) for line in marks_path.read_text(encoding="utf-8").splitlines()]
    assert [mark["kind"] for mark in marks] == ["consulted"]


def test_consult_polls_agents_without_osc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {
            "advisor": {
                "agent": "opencode",
                "model": "opencode-go/glm-5.3-flash",
                "effort": "high",
            },
            "max_calls": 3,
        },
        cfg,
        harness="claude",
    )
    screen = _block(1, ["Second read advice.", "status: reviewed", "verdict: proceed"])
    fake = FakeHc(live=True, address="t3", screens=["waiting\n", screen])
    _patch_hc(monkeypatch, fake, tmp_path)

    rc = ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "6"))
    assert rc == 0
    out = _read_json_out(capsys)
    send = fake.find("send")[0]
    assert "--wait" not in send
    assert fake.reads == 2
    assert out["status"] == "reviewed"
    assert out["advice"] == "Second read advice."
    assert out["reused"] is True


def test_consult_follow_up_ignores_previous_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": 3},
        cfg,
        harness="claude",
    )
    first = _block(1, ["First advice.", "status: reviewed", "verdict: proceed"])
    second = _block(2, ["Second advice.", "status: reviewed", "verdict: revise"])
    fake = FakeHc(live=True, address="t3", screens=[first, first + "\n" + second])
    _patch_hc(monkeypatch, fake, tmp_path)

    assert ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "3")) == 0
    out1 = _read_json_out(capsys)
    assert out1["call"] == 1
    assert out1["advice"] == "First advice."
    assert out1["verdict"] == "proceed"

    assert ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "3")) == 0
    out2 = _read_json_out(capsys)
    assert out2["call"] == 2
    assert out2["advice"] == "Second advice."
    assert out2["verdict"] == "revise"


def test_consult_send_failure_is_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": 3},
        cfg,
        harness="claude",
    )
    fake = FakeHc(live=True, address="t3", send_code=1)
    _patch_hc(monkeypatch, fake, tmp_path)

    rc = ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "3"))
    assert rc == 0
    out = _read_json_out(capsys)
    assert out["status"] == "unavailable"
    assert out["reason"] == "send failed"
    assert out["advice"] == ""
    assert out["verdict"] is None

    state = json.loads(
        ha.state_path_for("adv", state_dir=state_dir).read_text(encoding="utf-8")
    )
    assert state["calls"] == 1
    assert state["pending"] is None
    call_file = state_dir / "adv" / "calls" / "1.md"
    assert call_file.read_text(encoding="utf-8").startswith(
        "status: unavailable verdict: none\n"
    )


def test_consult_poll_timeout_keeps_pending_and_returns_unparsed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": 3},
        cfg,
        harness="claude",
    )
    fake = FakeHc(live=True, address="t3", screens=["still thinking...\n"])
    _patch_hc(monkeypatch, fake, tmp_path)

    rc = ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "3"))
    assert rc == 0
    out = _read_json_out(capsys)
    assert out["status"] == "unparsed"
    assert out["reason"] == "timeout"
    assert "still thinking..." in out["advice"]

    state = json.loads(
        ha.state_path_for("adv", state_dir=state_dir).read_text(encoding="utf-8")
    )
    assert state["calls"] == 1
    assert state["pending"]["call"] == 1
    assert state["pending"]["address"] == "t3"
    call_file = state_dir / "adv" / "calls" / "1.md"
    assert call_file.read_text(encoding="utf-8").startswith(
        "status: unparsed verdict: none\n"
    )


def test_consult_bad_status_clears_pending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": 3},
        cfg,
        harness="claude",
    )
    fake = FakeHc(
        live=True, address="t3", screens=[_block(1, ["Hmm.", "status: maybe"])]
    )
    _patch_hc(monkeypatch, fake, tmp_path)

    rc = ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "1"))
    assert rc == 0
    out = _read_json_out(capsys)
    assert out["status"] == "unparsed"
    assert out["reason"] == "bad_status"

    state = json.loads(
        ha.state_path_for("adv", state_dir=state_dir).read_text(encoding="utf-8")
    )
    assert state["calls"] == 1
    assert state["pending"] is None


def test_consult_write_ahead_retry_does_not_resend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": 3},
        cfg,
        harness="claude",
    )
    st = ha.state_path_for("adv", state_dir=state_dir)
    ha._save_state(
        st,
        {
            "calls": 1,
            "attempts": [{"call": 1, "forced": False}],
            "pending": {"call": 1, "address": "t1", "sent_at": "2026-01-01T00:00:00Z"},
            "agent": "claude",
            "model": "opus",
        },
    )
    fake = FakeHc(
        live=True,
        address="t1",
        screens=[_block(1, ["Retried advice.", "status: reviewed", "verdict: proceed"])],
    )
    _patch_hc(monkeypatch, fake, tmp_path)

    # No --brief: a pending retry must poll, never resend or count a new attempt.
    rc = ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "3", brief=None))
    assert rc == 0
    out = _read_json_out(capsys)
    assert fake.find("send") == []
    assert out["status"] == "reviewed"
    assert out["call"] == 1
    assert out["reused"] is True
    state = json.loads(st.read_text(encoding="utf-8"))
    assert state["pending"] is None
    assert state["calls"] == 1
    assert state["attempts"] == [{"call": 1, "forced": False}]

    # A dead terminal during the retry is unavailable and clears pending.
    ha._save_state(
        st,
        {
            "calls": 2,
            "attempts": [{"call": 1, "forced": False}, {"call": 2, "forced": False}],
            "pending": {"call": 2, "address": "t2", "sent_at": "2026-01-01T00:00:00Z"},
        },
    )
    dead = FakeHc(live=False)
    monkeypatch.setattr(ha, "_run_json_cmd", dead)
    rc2 = ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "3", brief=None))
    assert rc2 == 0
    out2 = _read_json_out(capsys)
    assert out2["status"] == "unavailable"
    assert out2["reason"] == "terminal not live"
    assert out2["call"] == 2
    assert dead.find("send") == []
    assert dead.reads == 0
    state2 = json.loads(st.read_text(encoding="utf-8"))
    assert state2["pending"] is None
    assert state2["calls"] == 2


def test_consult_counts_attempts_and_records_forced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    state_dir = tmp_path / "state"
    ha.save_config(
        {"advisor": {"agent": "claude", "model": "opus"}, "max_calls": 1},
        cfg,
        harness="claude",
    )
    st = ha.state_path_for("adv", state_dir=state_dir)
    fake = FakeHc(live=True, address="t3", send_code=1)
    _patch_hc(monkeypatch, fake, tmp_path)

    # A failed send still counts as an attempt.
    rc = ha.main(_consult_argv(cfg, state_dir, "--wait-timeout", "3"))
    assert rc == 0
    out = _read_json_out(capsys)
    assert out["status"] == "unavailable"
    state = json.loads(st.read_text(encoding="utf-8"))
    assert state["calls"] == 1
    assert state["attempts"] == [{"call": 1, "forced": False}]
    assert fake.find("send")

    # At the cap, the consult exits 3 without any hc call.
    before = len(fake.calls)
    assert ha.main(_consult_argv(cfg, state_dir)) == 3
    assert "call cap reached" in capsys.readouterr().err
    assert len(fake.calls) == before

    # --force-over-cap records the attempt as forced and counts past the cap.
    ok = FakeHc(
        live=True,
        address="t3",
        screens=[_block(2, ["Forced advice.", "status: reviewed", "verdict: proceed"])],
    )
    monkeypatch.setattr(ha, "_run_json_cmd", ok)
    rc3 = ha.main(
        _consult_argv(cfg, state_dir, "--force-over-cap", "--wait-timeout", "3")
    )
    assert rc3 == 0
    out3 = _read_json_out(capsys)
    assert out3["forced"] is True
    assert out3["call"] == 2
    assert out3["max_calls"] == 1
    state3 = json.loads(st.read_text(encoding="utf-8"))
    assert state3["attempts"] == [
        {"call": 1, "forced": False},
        {"call": 2, "forced": True},
    ]


def test_default_state_dir_respects_xdg(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg"))
    assert ha.default_state_dir() == tmp_path / "xdg" / "herdr-advisor"
    assert ha.state_path_for("adv") == tmp_path / "xdg" / "herdr-advisor" / "adv.state.json"

    monkeypatch.setenv("XDG_STATE_HOME", "")
    assert ha.default_state_dir() == Path.home() / ".local" / "state" / "herdr-advisor"

    monkeypatch.delenv("XDG_STATE_HOME")
    assert ha.default_state_dir() == Path.home() / ".local" / "state" / "herdr-advisor"


def test_state_migrates_from_legacy_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    legacy_root = tmp_path / "legacy-tmp"
    legacy_dir = legacy_root / "herdr-advisor"
    legacy_dir.mkdir(parents=True)
    legacy = legacy_dir / "adv.state.json"
    legacy.write_text(json.dumps({"calls": 2, "address": "t2"}), encoding="utf-8")
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(legacy_root))

    state_dir = tmp_path / "state"
    st = ha.state_path_for("adv", state_dir=state_dir)
    ha._migrate_legacy_state(st)
    assert json.loads(st.read_text(encoding="utf-8"))["calls"] == 2
    assert not legacy.exists()

    # Once the new state exists, a re-created legacy file is not copied again.
    ha._save_state(st, {"calls": 5})
    legacy.write_text(json.dumps({"calls": 9}), encoding="utf-8")
    ha._migrate_legacy_state(st)
    assert json.loads(st.read_text(encoding="utf-8"))["calls"] == 5


def test_close_is_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    state_dir = tmp_path / "state"
    monkeypatch.setattr(
        ha, "find_binary", lambda name: "/usr/local/bin/hc" if name == "hc" else None
    )
    fake = FakeHc()
    monkeypatch.setattr(ha, "_run_json_cmd", fake)

    for _ in range(2):
        assert ha.main(["close", "--name", "gone", "--state-dir", str(state_dir)]) == 0
        out = _read_json_out(capsys)
        assert out["closed"] == "gone"
        assert out["terminal_existed"] is False
        assert out["state_removed"] is True

    assert not ha.state_path_for("gone", state_dir=state_dir).exists()


def test_mark_records_consulted_skipped_and_conflict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    state_dir = tmp_path / "state"
    marks_path = state_dir / "adv" / "marks.jsonl"

    assert ha.main(["mark", "--name", "adv", "--state-dir", str(state_dir), "--consulted"]) == 0
    out = _read_json_out(capsys)
    assert out["kind"] == "consulted"
    assert out["reason"] is None
    assert out["marks"] == 1
    assert out["marks_path"] == str(marks_path)

    assert (
        ha.main(
            [
                "mark",
                "--name",
                "adv",
                "--state-dir",
                str(state_dir),
                "--skipped",
                "single-file fix",
            ]
        )
        == 0
    )
    out = _read_json_out(capsys)
    assert (out["kind"], out["reason"], out["marks"]) == ("skipped", "single-file fix", 2)

    assert (
        ha.main(
            [
                "mark",
                "--name",
                "adv",
                "--state-dir",
                str(state_dir),
                "--conflict",
                "advice said x.py:3 but the code disagrees",
            ]
        )
        == 0
    )
    out = _read_json_out(capsys)
    assert (out["kind"], out["marks"]) == ("conflict", 3)

    entries = [json.loads(line) for line in marks_path.read_text(encoding="utf-8").splitlines()]
    assert [entry["kind"] for entry in entries] == ["consulted", "skipped", "conflict"]
    assert entries[1]["reason"] == "single-file fix"
    assert entries[2]["reason"] == "advice said x.py:3 but the code disagrees"
    assert all(entry["at"].endswith("Z") for entry in entries)

    # A missing kind, a blank reason and an unknown kind are errors, not marks.
    assert ha.main(["mark", "--name", "adv", "--state-dir", str(state_dir)]) == 2
    assert "error" in json.loads(capsys.readouterr().err)
    assert (
        ha.main(
            ["mark", "--name", "adv", "--state-dir", str(state_dir), "--skipped", "   "]
        )
        == 2
    )
    assert "non-empty reason" in json.loads(capsys.readouterr().err)["error"]
    with pytest.raises(ValueError, match="mark kind"):
        ha.append_mark(state_dir, "adv", "bogus")
    assert len(marks_path.read_text(encoding="utf-8").splitlines()) == 3
