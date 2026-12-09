from __future__ import annotations

import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "plan-review" / "scripts"
SCRIPT_PATH = SCRIPTS / "plan_review.py"
sys.path.insert(0, str(SCRIPTS))
import plan_review as pr  # noqa: E402


def _make_profile(
    *,
    comprehension: dict | None = None,
    implementation_readiness: dict | None = None,
    zoom_out: dict | None = None,
    apply: dict | None = None,
) -> dict:
    return {
        "comprehension": comprehension
        or {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
        "implementation_readiness": implementation_readiness
        or {"agent": "current", "model": "opus", "effort": "medium"},
        "zoom_out": zoom_out
        or {"agent": "current", "model": "sonnet", "effort": "medium"},
        "apply": apply
        or {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
    }


def test_default_config_path_belongs_to_plan_review() -> None:
    assert pr.DEFAULT_CONFIG_PATH == Path.home() / ".config" / "plan-review" / "config.json"


def test_save_and_load_config_per_harness_v2(tmp_path: Path) -> None:
    cfg = tmp_path / "nested" / "config.json"
    agy_profile = _make_profile(
        implementation_readiness={"agent": "agy", "model": "gemini-4-neon-high", "effort": "medium"},
        zoom_out={"agent": "agy", "model": "gemini-4-argon", "effort": "medium"},
    )
    claude_profile = _make_profile(
        comprehension={"agent": "current", "model": "haiku", "effort": "low"},
        apply={"agent": "current", "model": "haiku", "effort": "low"},
    )
    pr.save_config(agy_profile, cfg, harness="agy")
    pr.save_config(claude_profile, cfg, harness="claude")

    assert stat.S_IMODE(cfg.stat().st_mode) == 0o600
    assert pr.load_config(cfg, "agy") == agy_profile
    assert pr.load_config(cfg, "claude") == claude_profile
    assert pr.load_config(cfg, "opencode") is None

    raw = json.loads(cfg.read_text(encoding="utf-8"))
    assert raw["version"] == 2
    assert sorted(raw["profiles"].keys()) == ["agy", "claude"]

    # Non-v2 legacy file is cleanly ignored
    cfg.write_text(json.dumps(agy_profile), encoding="utf-8")
    assert pr.load_config(cfg, "agy") is None


@pytest.mark.parametrize(
    "bad",
    [
        "not-a-dict",
        {},
        # Missing one required slot
        {
            "comprehension": {"agent": "current", "model": "haiku", "effort": "low"},
            "implementation_readiness": {"agent": "current", "model": "opus", "effort": "medium"},
            "zoom_out": {"agent": "current", "model": "sonnet", "effort": "medium"},
        },
        # Unknown extra slot
        {**_make_profile(), "extra_slot": {"agent": "current", "model": "haiku", "effort": "low"}},
        # Missing model on non-custom
        _make_profile(comprehension={"agent": "opencode", "effort": "low"}),
        # Missing effort on non-custom
        _make_profile(apply={"agent": "current", "model": "haiku"}),
        # Invalid effort
        _make_profile(zoom_out={"agent": "current", "model": "sonnet", "effort": "turbo"}),
        # Invalid agent
        _make_profile(comprehension={"agent": "unknown", "model": "x", "effort": "low"}),
        # Custom missing cmd
        _make_profile(comprehension={"agent": "custom"}),
    ],
)
def test_validate_profile_rejects_invalid_inputs(bad: object) -> None:
    with pytest.raises(ValueError):
        pr.validate_profile(bad)


def test_validate_profile_accepts_custom_slot() -> None:
    profile = _make_profile(
        comprehension={"agent": "custom", "cmd": ["my-reviewer", "--ro"]},
    )
    normalized = pr.validate_profile(profile)
    assert normalized["comprehension"] == {"agent": "custom", "cmd": ["my-reviewer", "--ro"]}


def test_analyze_delegation_native_vs_external() -> None:
    native = _make_profile(
        comprehension={"agent": "current", "model": "haiku", "effort": "low"},
        implementation_readiness={"agent": "current", "model": "opus", "effort": "medium"},
        zoom_out={"agent": "current", "model": "sonnet", "effort": "medium"},
        apply={"agent": "current", "model": "haiku", "effort": "low"},
    )
    assert pr.analyze_delegation(native) == (False, [])

    mixed = _make_profile()
    assert pr.analyze_delegation(mixed) == (True, ["comprehension", "apply"])


def test_discover_env_reports_plan_review_config_and_delegation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "config.json"
    pr.save_config(
        _make_profile(
            implementation_readiness={"agent": "agy", "model": "gemini-4-neon-high", "effort": "medium"},
            zoom_out={"agent": "agy", "model": "gemini-4-argon", "effort": "medium"},
        ),
        cfg,
        harness="agy",
    )
    pr.save_config(
        _make_profile(
            comprehension={"agent": "current", "model": "haiku", "effort": "low"},
            apply={"agent": "current", "model": "haiku", "effort": "low"},
        ),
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
    monkeypatch.setattr(pr.hd, "find_binary", lambda name: bins.get(name))
    monkeypatch.setenv("HC_TERMINAL_ID", "t58")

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

    # Fast-path when saved_config exists: zero model subprocesses called
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError(f"should not run subprocess in fast-path: {a}")),
    )
    fast_agy = pr.discover_env(cfg, harness="agy")
    assert fast_agy["models_probed"] is False
    assert fast_agy["agents"]["opencode"]["models"] == []
    assert fast_agy["agents"]["opencode"]["model_efforts"] == {}
    assert fast_agy["agents"]["opencode"]["supports_effort"] is True
    assert fast_agy["agents"]["claude"]["efforts"] == ["low", "medium", "high", "xhigh", "max"]
    assert fast_agy["hc_templates"] == []

    monkeypatch.setattr(subprocess, "run", fake_run)

    env_agy = pr.discover_env(cfg, harness="agy", include_models=True)
    assert env_agy["models_probed"] is True
    assert env_agy["config_path"] == str(cfg)
    assert env_agy["current_harness"] == "agy"
    assert env_agy["all_harnesses"] == ["agy", "claude"]
    assert env_agy["needs_delegate"] is True
    assert env_agy["external_slots"] == ["comprehension", "implementation_readiness", "zoom_out", "apply"]
    assert env_agy["agents"]["opencode"]["efforts"] == ["low", "high", "max"]
    assert env_agy["hc_templates"] == ["claude-chat"]

    env_claude = pr.discover_env(cfg, harness="claude", include_models=True)
    assert env_claude["current_harness"] == "claude"
    assert env_claude["needs_delegate"] is False
    assert env_claude["external_slots"] == []


def test_cli_save_config_and_discover_roundtrip(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    profile = _make_profile()

    save_res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "save-config",
            json.dumps(profile),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert save_res.returncode == 0, save_res.stderr
    saved_out = json.loads(save_res.stdout)
    assert saved_out["saved"] == str(cfg)
    assert saved_out["harness"] == "claude"
    assert saved_out["needs_delegate"] is True
    assert saved_out["external_slots"] == ["comprehension", "apply"]

    disc_res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "discover",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert disc_res.returncode == 0, disc_res.stderr
    disc_out = json.loads(disc_res.stdout)
    assert disc_out["config_path"] == str(cfg)
    assert disc_out["saved_config"] == profile
    assert disc_out["external_slots"] == ["comprehension", "apply"]


def test_cli_launch_dry_run_read_only_and_writable(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    pr.save_config(
        _make_profile(
            comprehension={"agent": "claude", "model": "haiku", "effort": "low", "on": "gpu-box"},
            implementation_readiness={"agent": "opencode", "model": "opencode-go/glm-5.3-flash", "effort": "high"},
            zoom_out={"agent": "custom", "cmd": ["my-zoom", "--ro"]},
            apply={"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
        ),
        cfg,
        harness="agy",
    )

    for slot_name, expected_terminal in (
        ("comprehension", "gpu-box/pr-demo-r1-comp"),
        ("implementation_readiness", "pr-demo-r1-impl"),
        ("zoom_out", "pr-demo-r1-zoom"),
    ):
        short_name = expected_terminal.split("/")[-1]
        res = subprocess.run(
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
                "--slot",
                slot_name,
                "--name",
                short_name,
                "--cwd",
                str(tmp_path),
                "--prompt",
                "Review plan",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, res.stderr
        out = json.loads(res.stdout)
        assert out["read_only"] is True
        assert out["terminal"] == expected_terminal
        assert "--label" in out["cmd"]
        assert "herdr-delegate.mode=read-only" in out["cmd"]
        assert f"herdr-delegate.task={slot_name}" in out["cmd"]
        if slot_name == "zoom_out":
            assert out["agent"] == "custom"
            assert out["cmd"][-2:] == ["my-zoom", "--ro"]

    res_apply = subprocess.run(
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
            "--slot",
            "apply",
            "--name",
            "pr-demo-apply",
            "--cwd",
            str(tmp_path),
            "--prompt",
            "Apply fixes",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_apply.returncode == 0, res_apply.stderr
    apply_out = json.loads(res_apply.stdout)
    assert apply_out["read_only"] is False
    assert "herdr-delegate.mode=read-only" not in apply_out["cmd"]
    assert "herdr-delegate.task=apply" in apply_out["cmd"]


def test_cli_launch_rejects_current_agent_and_missing_profile(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"

    missing_res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "launch",
            "--dry-run",
            "--slot",
            "comprehension",
            "--name",
            "pr-demo-r1-comp",
            "--prompt",
            "Review",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert missing_res.returncode == 2
    assert "no plan-review config" in json.loads(missing_res.stderr)["error"]

    pr.save_config(_make_profile(), cfg, harness="claude")
    current_res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "launch",
            "--dry-run",
            "--slot",
            "implementation_readiness",
            "--name",
            "pr-demo-r1-impl",
            "--prompt",
            "Review",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert current_res.returncode == 2
    assert "current" in json.loads(current_res.stderr)["error"]


def test_opencode_and_agy_optional_effort_and_capability_rejection(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    valid_profile = {
        "comprehension": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
        "implementation_readiness": {"agent": "agy", "model": "gemini-4-neon-high"},
        "zoom_out": {"agent": "opencode", "model": "opencode-go/glm-5.3-flash", "effort": "high"},
        "apply": {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "low"},
    }
    res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "save-config",
            json.dumps(valid_profile),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["warnings"] == []

    # Reject unsupported opencode variant (medium on deepseek-v4.1-flash)
    bad_oc = dict(valid_profile)
    bad_oc["comprehension"] = {
        "agent": "opencode",
        "model": "opencode-go/deepseek-v4.1-flash",
        "effort": "medium",
    }
    bad_oc_res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "save-config",
            json.dumps(bad_oc),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_oc_res.returncode == 2
    assert "supported: low, high, max" in json.loads(bad_oc_res.stderr)["error"]

    # Reject unsupported claude effort (none)
    bad_cl = dict(valid_profile)
    bad_cl["implementation_readiness"] = {"agent": "current", "model": "opus", "effort": "none"}
    bad_cl_res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "save-config",
            json.dumps(bad_cl),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_cl_res.returncode == 2
    assert "not supported by claude" in json.loads(bad_cl_res.stderr)["error"]


def test_launch_round_dry_run_mixed_round1_and_round2(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    prompt_dir = tmp_path / "prompts"
    pr.save_config(
        _make_profile(
            comprehension={"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
            implementation_readiness={"agent": "claude", "model": "opus", "effort": "medium"},
            zoom_out={"agent": "current", "model": "sonnet", "effort": "medium"},
            apply={"agent": "current", "model": "haiku", "effort": "low"},
        ),
        cfg,
        harness="claude",
    )

    long_slug = "very-long-plan-slug-name-exceeding-limit"
    r1 = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "launch-round",
            "--dry-run",
            "--plan",
            "/repo/docs/tasks/plan-demo.md",
            "--spec",
            "none",
            "--cwd",
            str(tmp_path),
            "--slug",
            long_slug,
            "--round",
            "1",
            "--lenses",
            "comprehension,implementation_readiness,zoom_out",
            "--prompt-dir",
            str(prompt_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r1.returncode == 0, r1.stderr
    out1 = json.loads(r1.stdout)
    assert len(out1["native"]) == 1
    assert out1["native"][0]["slot"] == "zoom_out"
    assert len(out1["external"]) == 2

    by_slot = {item["slot"]: item for item in out1["external"]}
    comp = by_slot["comprehension"]
    impl = by_slot["implementation_readiness"]
    assert comp["read_only"] is True
    assert impl["read_only"] is True
    assert len(comp["terminal"]) <= 32
    assert len(impl["terminal"]) <= 32
    assert "Write your report to" in Path(comp["prompt_file"]).read_text(encoding="utf-8")
    assert "Write your report to" not in Path(impl["prompt_file"]).read_text(encoding="utf-8")

    r2 = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "claude",
            "launch-round",
            "--dry-run",
            "--plan",
            "/repo/docs/tasks/plan-demo.md",
            "--cwd",
            str(tmp_path),
            "--slug",
            "demo",
            "--round",
            "2",
            "--lenses",
            "comprehension",
            "--round2-edits",
            "B1: updated T2 owns",
            "--prompt-dir",
            str(prompt_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r2.returncode == 0, r2.stderr
    out2 = json.loads(r2.stdout)
    r2_prompt = Path(out2["external"][0]["prompt_file"]).read_text(encoding="utf-8")
    assert "Round 2: skip the prelude" in r2_prompt
    assert "B1: updated T2 owns" in r2_prompt


def test_agy_rejects_current_agent_in_config(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    bad_profile = _make_profile(
        implementation_readiness={"agent": "current", "model": "gemini-4-neon-high", "effort": "medium"},
        zoom_out={"agent": "agy", "model": "gemini-4-argon", "effort": "medium"},
    )
    with pytest.raises(ValueError, match="cannot be 'current' for harness 'agy'"):
        pr.validate_profile(bad_profile, harness="agy")
    with pytest.raises(ValueError, match="cannot be 'current' for harness 'agy'"):
        pr.save_config(bad_profile, cfg, harness="agy")

    res = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT_PATH),
            "--config",
            str(cfg),
            "--harness",
            "agy",
            "save-config",
            json.dumps(bad_profile),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 2
    err = json.loads(res.stderr)["error"]
    assert "current" in err and "agy" in err
