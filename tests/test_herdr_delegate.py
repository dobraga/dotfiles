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


def test_v2_store_save_and_load_per_harness(tmp_path: Path) -> None:
    cfg = tmp_path / "nested" / "store.json"
    hd.save_v2_profile(cfg, "agy", {"slot": "a"})
    hd.save_v2_profile(cfg, "claude", {"slot": "b"})

    assert stat.S_IMODE(cfg.stat().st_mode) == 0o600
    assert hd.load_v2_profile(cfg, "agy") == {"slot": "a"}
    assert hd.load_v2_profile(cfg, "claude") == {"slot": "b"}
    assert hd.load_v2_profile(cfg, "opencode") is None

    raw = json.loads(cfg.read_text(encoding="utf-8"))
    assert raw["version"] == 2
    assert sorted(raw["profiles"].keys()) == ["agy", "claude"]

    # Non-v2 legacy file is cleanly ignored
    cfg.write_text(json.dumps({"slot": "legacy"}), encoding="utf-8")
    assert hd.load_v2_profile(cfg, "agy") is None


def test_discover_capabilities_fast_path_and_live_probing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bins = {
        "hc": "/usr/local/bin/hc",
        "opencode": "/Users/test/.opencode/bin/opencode",
        "claude": "/usr/local/bin/claude",
        "agy": None,
        "codex": None,
    }
    monkeypatch.setattr(hd, "find_binary", lambda name: bins.get(name))
    monkeypatch.setenv("HC_TERMINAL_ID", "t58")

    # Fast-path include_models=False: zero subprocesses called
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError(f"should not run subprocess in fast-path: {a}")),
    )
    fast = hd.discover_capabilities(harness="agy", include_models=False)
    assert fast["models_probed"] is False
    assert fast["current_harness"] == "agy"
    assert fast["agents"]["opencode"]["models"] == []
    assert fast["agents"]["opencode"]["efforts"] == []
    assert fast["agents"]["opencode"]["model_efforts"] == {}
    assert fast["agents"]["opencode"]["supports_effort"] is True
    assert fast["agents"]["claude"]["supports_effort"] is True
    assert fast["agents"]["claude"]["efforts"] == ["low", "medium", "high", "xhigh", "max"]
    assert fast["agents"]["codex"]["supports_effort"] is True
    assert fast["agents"]["agy"]["supports_effort"] is True
    assert fast["hc_templates"] == []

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
    env = hd.discover_capabilities(harness="agy", include_models=True)
    assert env["models_probed"] is True
    assert env["agents"]["opencode"]["models"] == [
        "opencode-go/deepseek-v4.1-flash",
        "opencode-go/glm-5.3-flash",
    ]
    assert env["agents"]["opencode"]["efforts"] == ["low", "high", "max"]
    assert env["agents"]["opencode"]["model_efforts"] == {
        "opencode-go/deepseek-v4.1-flash": ["low", "high", "max"],
        "opencode-go/glm-5.3-flash": ["low", "high", "max"],
    }
    assert env["agents"]["claude"]["efforts"] == ["low", "medium", "high", "xhigh", "max"]
    assert env["hc_templates"] == ["claude-chat"]


def test_build_agent_argv_variants_and_read_only() -> None:
    oc, inline_oc = hd.build_agent_argv(
        "opencode", model="opencode-go/deepseek-v4.1-flash", agent_bin="/bin/opencode", prompt="fix"
    )
    assert oc == ["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash", "-p", "fix"]
    assert inline_oc is True

    oc_eff, _ = hd.build_agent_argv(
        "opencode", model="opencode-go/deepseek-v4.1-flash", effort="high", agent_bin="/bin/opencode", prompt="fix"
    )
    assert oc_eff == ["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash#high", "-p", "fix"]

    oc_pre, _ = hd.build_agent_argv(
        "opencode", model="opencode-go/deepseek-v4.1-flash#max", effort="low", agent_bin="/bin/opencode", prompt="fix"
    )
    assert oc_pre == ["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash#max", "-p", "fix"]

    oc_ro, _ = hd.build_agent_argv(
        "opencode", model="opencode-go/deepseek-v4.1-flash", agent_bin="/bin/opencode", prompt="scan", read_only=True
    )
    assert oc_ro == ["/bin/opencode", "mini", "-m", "opencode-go/deepseek-v4.1-flash", "-p", "scan"]

    cl_ro, _ = hd.build_agent_argv("claude", model="haiku", effort="low", agent_bin="/bin/claude", prompt="scan", read_only=True)
    assert cl_ro == ["/bin/claude", "--model", "haiku", "--effort", "low", "--tools", "Read,Grep,Glob", "scan"]

    agy_ro, _ = hd.build_agent_argv("agy", model="gemini-4-hydrogen-low", effort="high", agent_bin="/bin/agy", prompt="scan", read_only=True)
    assert agy_ro == ["/bin/agy", "--model", "gemini-4-hydrogen-low", "--effort", "high", "--mode", "accept-edits", "-i", "scan"]

    cdx_ro, _ = hd.build_agent_argv(
        "codex", model="gpt-5", effort="high", agent_bin="/bin/codex", prompt="scan", read_only=True
    )
    assert cdx_ro == [
        "/bin/codex",
        "--no-daemon",
        "--model",
        "gpt-5",
        "-c",
        "model_reasoning_effort=high",
        "--sandbox",
        "read-only",
        "scan",
    ]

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


def test_validate_slots_capabilities_and_cli_launch_explicit(tmp_path: Path) -> None:
    oc_map = {
        "opencode-go/deepseek-v4.1-flash": ["low", "high", "max"],
        "opencode-go/mimo-v2.6-flash": [],
    }
    agent_map = {
        "claude": ["low", "medium", "high", "xhigh", "max"],
        "agy": ["none", "low", "medium", "high", "xhigh", "max"],
        "codex": ["low", "medium", "high", "xhigh"],
    }
    with pytest.raises(ValueError, match="supported: low, high, max"):
        hd.validate_slots_capabilities(
            [("workers.mid", {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "xhigh"})],
            harness="claude",
            agent_efforts=agent_map,
            opencode_model_efforts=oc_map,
        )
    with pytest.raises(ValueError, match="does not support effort variants"):
        hd.validate_slots_capabilities(
            [("workers.cheap", {"agent": "opencode", "model": "opencode-go/mimo-v2.6-flash", "effort": "low"})],
            harness="claude",
            agent_efforts=agent_map,
            opencode_model_efforts=oc_map,
        )
    hd.validate_slots_capabilities(
        [("workers.cheap", {"agent": "opencode", "model": "opencode-go/mimo-v2.6-flash"})],
        harness="claude",
        agent_efforts=agent_map,
        opencode_model_efforts=oc_map,
    )
    with pytest.raises(ValueError, match="supported: low, medium, high, xhigh, max"):
        hd.validate_slots_capabilities(
            [("planner", {"agent": "current", "model": "opus", "effort": "none"})],
            harness="claude",
            agent_efforts=agent_map,
            opencode_model_efforts=oc_map,
        )
    with pytest.raises(ValueError, match="cannot be 'current' for harness 'agy'"):
        hd._validate_slot(
            {"agent": "current", "model": "gemini-4-neon-high", "effort": "high"},
            "planner",
            harness="agy",
        )
    with pytest.raises(ValueError, match="cannot be 'current' for harness 'agy'"):
        hd.validate_slots_capabilities(
            [("planner", {"agent": "current", "model": "gemini-4-neon-high", "effort": "high"})],
            harness="agy",
            agent_efforts=agent_map,
            opencode_model_efforts=oc_map,
        )
    assert hd._validate_slot(
        {"agent": "current", "model": "opus", "effort": "high"},
        "planner",
        harness="claude",
    ) == {"agent": "current", "model": "opus", "effort": "high"}

    res_ok = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--harness",
            "agy",
            "launch",
            "--dry-run",
            "--agent",
            "opencode",
            "--model",
            "opencode-go/deepseek-v4.1-flash",
            "--effort",
            "max",
            "--name",
            "oc-max",
            "--cwd",
            str(tmp_path),
            "--prompt",
            "go",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_ok.returncode == 0, res_ok.stderr
    out_ok = json.loads(res_ok.stdout)
    assert out_ok["effort_applied"] is True
    assert "opencode-go/deepseek-v4.1-flash#max" in out_ok["cmd"]

    res_bad = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--harness",
            "agy",
            "launch",
            "--dry-run",
            "--agent",
            "opencode",
            "--model",
            "opencode-go/deepseek-v4.1-flash",
            "--effort",
            "xhigh",
            "--name",
            "oc-bad",
            "--prompt",
            "go",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_bad.returncode == 2
    assert "supported: low, high, max" in json.loads(res_bad.stderr)["error"]

    res_cur = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "launch",
            "--dry-run",
            "--agent",
            "current",
            "--name",
            "cur-bad",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_cur.returncode == 2


def test_collect_terminals_reply_file_fallback_and_blocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reply_dir = tmp_path / "replies"
    reply_dir.mkdir()
    (reply_dir / "t-file.md").write_text("Done via reply file\n", encoding="utf-8")

    monkeypatch.setattr(hd, "find_binary", lambda name: "/usr/local/bin/hc" if name == "hc" else None)
    calls: list[list[str]] = []

    def fake_run_json(cmd: list[str], timeout: int = 60):
        calls.append(cmd)
        if cmd[:3] == ["/usr/local/bin/hc", "get", "--json"]:
            term = cmd[3]
            if term == "t-file":
                return 0, {"address": "t1", "state": "live", "status": "idle"}, "", ""
            if term == "t-read":
                return 0, {"address": "t2", "state": "finished", "status": "done"}, "", ""
            if term == "t-blk":
                return 0, {"address": "t3", "state": "live", "status": "blocked"}, "", ""
        if cmd[:2] == ["/usr/local/bin/hc", "read"]:
            addr = cmd[-1]
            if addr == "t2":
                return 0, None, "Screen output from t2", ""
            if addr == "t3":
                return 0, None, "Allow tool? [y/n]", ""
        return 0, None, "", ""

    monkeypatch.setattr(hd, "_run_json_cmd", fake_run_json)
    code, payload = hd.collect_terminals(
        ["t-file", "t-read", "t-blk"], reply_dir=reply_dir, lines=150
    )
    assert code == 3
    assert payload["blocked"] == ["t-blk"]
    assert payload["cleaned"] == ["t-file", "t-read"]
    by_term = {r["terminal"]: r for r in payload["results"]}
    assert by_term["t-file"]["source"] == "reply_file"
    assert "Done via reply file" in by_term["t-file"]["reply"]
    assert by_term["t-read"]["source"] == "hc_read"
    assert by_term["t-read"]["reply"] == "Screen output from t2"
    assert by_term["t-blk"]["blocked"] is True
    assert by_term["t-blk"]["cleaned"] is False
    assert ["/usr/local/bin/hc", "kill", "t3"] not in calls
    assert ["/usr/local/bin/hc", "rm", "t3"] not in calls
    assert ["/usr/local/bin/hc", "kill", "t1"] in calls
    assert ["/usr/local/bin/hc", "rm", "t1"] in calls
    assert ["/usr/local/bin/hc", "rm", "t2"] in calls


def test_reply_candidates_uses_tmp_fallback_only_for_default_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    default_tmp = tmp_path / "var-folders-tmp"
    monkeypatch.setattr(hd.tempfile, "gettempdir", lambda: str(default_tmp))
    default_reply_dir = default_tmp / "herdr-delegate"
    fallback_dir = tmp_path / "slash-tmp" / "herdr-delegate"

    default_cands = hd._reply_candidates(default_reply_dir, "worker-1", fallback_dir=fallback_dir)
    assert default_cands == [default_reply_dir / "worker-1.md", fallback_dir / "worker-1.md"]

    custom_dir = tmp_path / "custom-replies"
    custom_cands = hd._reply_candidates(custom_dir, "worker-1", fallback_dir=fallback_dir)
    assert custom_cands == [custom_dir / "worker-1.md"]


def test_cleanup_terminals_filters_prefix_skips_self_and_live(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(hd, "find_binary", lambda name: "/usr/local/bin/hc" if name == "hc" else None)
    monkeypatch.setenv("HC_TERMINAL_ID", "t-self")
    calls: list[list[str]] = []

    def fake_run_json(cmd: list[str], timeout: int = 60):
        calls.append(cmd)
        if cmd[:3] == ["/usr/local/bin/hc", "ls", "--all"]:
            return (
                0,
                {
                    "terminals": [
                        {"address": "t-self", "name": "pr-self", "state": "live"},
                        {"address": "t10", "name": "pr-demo-r1-comp", "state": "finished"},
                        {"address": "t11", "name": "pr-demo-r1-impl", "state": "live"},
                        {"address": "t12", "name": "other-task", "state": "finished"},
                    ]
                },
                "",
                "",
            )
        return 0, None, "", ""

    monkeypatch.setattr(hd, "_run_json_cmd", fake_run_json)
    res = hd.cleanup_terminals(prefix="pr-")
    assert res["matched"] == ["pr-demo-r1-comp", "pr-demo-r1-impl"]
    assert res["removed"] == ["pr-demo-r1-comp"]
    assert res["skipped_live"] == ["pr-demo-r1-impl"]
    assert ["/usr/local/bin/hc", "rm", "t10"] in calls
    assert ["/usr/local/bin/hc", "kill", "t11"] not in calls

    calls.clear()
    res_live = hd.cleanup_terminals(prefix="pr-", include_live=True)
    assert res_live["removed"] == ["pr-demo-r1-comp", "pr-demo-r1-impl"]
    assert ["/usr/local/bin/hc", "kill", "t11"] in calls
    assert ["/usr/local/bin/hc", "rm", "t11"] in calls
