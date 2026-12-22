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


def _make_profile(*, reviewer: dict | None = None) -> dict:
    return {"reviewer": reviewer or {"agent": "current", "model": "opus", "effort": "medium"}}


def test_default_config_path_belongs_to_plan_review() -> None:
    assert pr.DEFAULT_CONFIG_PATH == Path.home() / ".config" / "plan-review" / "config.json"


def test_save_and_load_config_per_harness_v2(tmp_path: Path) -> None:
    cfg = tmp_path / "nested" / "config.json"
    agy_profile = _make_profile(
        reviewer={"agent": "agy", "model": "gemini-4-neon-high", "effort": "medium"}
    )
    claude_profile = _make_profile()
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


def test_load_config_legacy_fallback(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    impl = {"agent": "claude", "model": "opus", "effort": "medium"}
    zoom = {"agent": "current", "model": "sonnet", "effort": "medium"}
    comp = {"agent": "current", "model": "haiku", "effort": "low"}
    apply = {"agent": "current", "model": "haiku", "effort": "low"}
    legacy = {
        "comprehension": comp,
        "implementation_readiness": impl,
        "zoom_out": zoom,
        "apply": apply,
    }
    cases = [
        (legacy, impl, ["reviewer"]),
        ({"comprehension": comp, "zoom_out": zoom, "apply": apply}, zoom, []),
        ({"comprehension": comp, "apply": apply}, comp, []),
        ({**legacy, "reviewer": zoom}, zoom, []),
        ({**legacy, "implementation_readiness": "broken"}, zoom, []),
        ({"apply": apply}, None, []),
    ]
    for stored, slot, external in cases:
        cfg.write_text(
            json.dumps({"version": 2, "profiles": {"claude": stored}}), encoding="utf-8"
        )
        expected = None if slot is None else {"reviewer": slot}
        assert pr.load_config(cfg, "claude") == expected
        env = pr.discover_env(cfg, harness="claude", include_models=False)
        assert env["saved_config"] == expected
        assert env["external_slots"] == external
        assert pr.analyze_delegation(expected) == (bool(external), external)


@pytest.mark.parametrize(
    "bad",
    [
        "not-a-dict",
        {},
        # Legacy 4-slot profile is load-only, never accepted for saving
        {
            "comprehension": {"agent": "current", "model": "haiku", "effort": "low"},
            "implementation_readiness": {"agent": "current", "model": "opus", "effort": "medium"},
            "zoom_out": {"agent": "current", "model": "sonnet", "effort": "medium"},
            "apply": {"agent": "current", "model": "haiku", "effort": "low"},
        },
        # Unknown extra slots
        {**_make_profile(), "extra_slot": {"agent": "current", "model": "haiku", "effort": "low"}},
        {**_make_profile(), "apply": {"agent": "current", "model": "haiku", "effort": "low"}},
        # Missing model on non-custom
        _make_profile(reviewer={"agent": "opencode", "effort": "low"}),
        # Missing effort on non-custom
        _make_profile(reviewer={"agent": "current", "model": "haiku"}),
        # Invalid effort
        _make_profile(reviewer={"agent": "current", "model": "sonnet", "effort": "turbo"}),
        # Invalid agent
        _make_profile(reviewer={"agent": "unknown", "model": "x", "effort": "low"}),
        # Custom missing cmd
        _make_profile(reviewer={"agent": "custom"}),
    ],
)
def test_validate_profile_rejects_invalid_inputs(bad: object) -> None:
    with pytest.raises(ValueError):
        pr.validate_profile(bad)


def test_validate_profile_accepts_custom_slot() -> None:
    profile = _make_profile(reviewer={"agent": "custom", "cmd": ["my-reviewer", "--ro"]})
    normalized = pr.validate_profile(profile)
    assert normalized["reviewer"] == {"agent": "custom", "cmd": ["my-reviewer", "--ro"]}


def test_analyze_delegation_native_vs_external() -> None:
    assert pr.analyze_delegation(_make_profile()) == (False, [])
    external = _make_profile(reviewer={"agent": "claude", "model": "haiku", "effort": "low"})
    assert pr.analyze_delegation(external) == (True, ["reviewer"])


def test_discover_env_reports_plan_review_config_and_delegation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "config.json"
    pr.save_config(
        _make_profile(reviewer={"agent": "agy", "model": "gemini-4-argon", "effort": "medium"}),
        cfg,
        harness="agy",
    )
    pr.save_config(_make_profile(), cfg, harness="claude")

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
    assert env_agy["external_slots"] == ["reviewer"]
    assert env_agy["agents"]["opencode"]["efforts"] == ["low", "high", "max"]
    assert env_agy["hc_templates"] == ["claude-chat"]

    env_claude = pr.discover_env(cfg, harness="claude", include_models=True)
    assert env_claude["current_harness"] == "claude"
    assert env_claude["needs_delegate"] is False
    assert env_claude["external_slots"] == []


def test_cli_save_config_and_discover_roundtrip(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    profile = _make_profile(reviewer={"agent": "claude", "model": "haiku", "effort": "low"})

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
    assert saved_out["external_slots"] == ["reviewer"]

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
    assert disc_out["external_slots"] == ["reviewer"]


def test_cli_launch_dry_run_reviewer(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"

    def launch(slot: str, name: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603 - fixed local script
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
                slot,
                "--name",
                name,
                "--cwd",
                str(tmp_path),
                "--prompt",
                "Review plan",
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    for reviewer, terminal in (
        ({"agent": "claude", "model": "haiku", "effort": "low", "on": "gpu-box"}, "gpu-box/pr-demo-r1-rev"),
        ({"agent": "custom", "cmd": ["my-review", "--ro"]}, "pr-demo-r1-rev"),
    ):
        pr.save_config(_make_profile(reviewer=reviewer), cfg, harness="agy")
        res = launch("reviewer", "pr-demo-r1-rev")
        assert res.returncode == 0, res.stderr
        out = json.loads(res.stdout)
        assert out["read_only"] is True
        assert out["terminal"] == terminal
        assert "herdr-delegate.mode=read-only" in out["cmd"]
        assert "herdr-delegate.task=reviewer" in out["cmd"]
        if reviewer["agent"] == "custom":
            assert out["cmd"][-2:] == ["my-review", "--ro"]

    res_apply = launch("apply", "pr-demo-apply")
    assert res_apply.returncode == 2
    assert "invalid choice" in res_apply.stderr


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
            "reviewer",
            "--name",
            "pr-demo-r1-rev",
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
            "reviewer",
            "--name",
            "pr-demo-r1-rev",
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

    def save(reviewer: dict) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603 - fixed local script
            [
                sys.executable,
                "-I",
                str(SCRIPT_PATH),
                "--config",
                str(cfg),
                "--harness",
                "claude",
                "save-config",
                json.dumps(_make_profile(reviewer=reviewer)),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    for valid in (
        {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
        {"agent": "agy", "model": "gemini-4-neon-high"},
        {"agent": "opencode", "model": "opencode-go/glm-5.3-flash", "effort": "high"},
    ):
        res = save(valid)
        assert res.returncode == 0, res.stderr
        assert json.loads(res.stdout)["warnings"] == []

    # Reject unsupported opencode variant (medium on deepseek-v4.1-flash)
    bad_oc_res = save(
        {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash", "effort": "medium"}
    )
    assert bad_oc_res.returncode == 2
    assert "supported: low, high, max" in json.loads(bad_oc_res.stderr)["error"]

    # Reject unsupported claude effort (none)
    bad_cl_res = save({"agent": "current", "model": "opus", "effort": "none"})
    assert bad_cl_res.returncode == 2
    assert "not supported by claude" in json.loads(bad_cl_res.stderr)["error"]


def test_launch_round_dry_run_round1_and_optin_round2(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    prompt_dir = tmp_path / "prompts"

    def launch_round(reviewer: dict, *extra: str) -> subprocess.CompletedProcess[str]:
        pr.save_config(_make_profile(reviewer=reviewer), cfg, harness="claude")
        return subprocess.run(  # noqa: S603 - fixed local script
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
                "very-long-plan-slug-name-exceeding-limit",
                "--prompt-dir",
                str(prompt_dir),
                *extra,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    native = launch_round(_make_profile()["reviewer"])
    assert native.returncode == 0, native.stderr
    out = json.loads(native.stdout)
    assert out["external"] == []
    assert [item["slot"] for item in out["native"]] == ["reviewer"]
    assert "reviewer.md" in out["native"][0]["prompt"]

    for reviewer, needs_report_file in (
        ({"agent": "claude", "model": "opus", "effort": "medium"}, False),
        ({"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"}, True),
    ):
        res = launch_round(reviewer)
        assert res.returncode == 0, res.stderr
        out = json.loads(res.stdout)
        assert out["native"] == []
        (item,) = out["external"]
        assert item["read_only"] is True
        assert item["terminal"].endswith("-rev")
        assert len(item["terminal"]) <= 32
        prompt = Path(item["prompt_file"]).read_text(encoding="utf-8")
        assert ("Write your report to" in prompt) is needs_report_file
        assert "Round 2" not in prompt

    r2 = launch_round(
        _make_profile()["reviewer"], "--round", "2", "--round2-edits", "B1: updated T2 owns"
    )
    assert r2.returncode == 0, r2.stderr
    assert (
        "Round 2: report only semantic defects in these applied edits or caused by them: "
        "B1: updated T2 owns"
    ) in json.loads(r2.stdout)["native"][0]["prompt"]

    old = launch_round(_make_profile()["reviewer"], "--lenses", "comprehension")
    assert old.returncode == 2
    assert "--lenses" in json.loads(old.stderr)["error"]


def test_agy_rejects_current_agent_in_config(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    bad_profile = _make_profile(
        reviewer={"agent": "current", "model": "gemini-4-neon-high", "effort": "medium"}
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
