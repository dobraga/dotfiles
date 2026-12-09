from __future__ import annotations

import hashlib
import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "code-review" / "scripts"
SCRIPT_PATH = SCRIPTS / "code_review.py"
sys.path.insert(0, str(SCRIPTS))
import code_review as cr  # noqa: E402


def _make_profile(
    *,
    reviewer: dict | None = None,
    fact_checker: dict | None = None,
) -> dict:
    return {
        "reviewer": reviewer
        or {"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
        "fact_checker": fact_checker
        or {"agent": "current", "model": "haiku", "effort": "low"},
    }


def _write_manifest(
    tmp_path: Path,
    *,
    group_ids: list[int],
    pr_context: dict | None = None,
) -> tuple[Path, Path]:
    run_dir = tmp_path / "run-20260101-1200-42"
    run_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for gid in group_ids:
        bundle = run_dir / f"group-{gid}.md"
        bundle.write_text(f"# Review Group {gid}\n", encoding="utf-8")
        entries.append(
            {
                "id": gid,
                "label": f"group-{gid}",
                "files": [],
                "changed_lines": 1,
                "bundle_path": str(bundle),
            }
        )
    manifest: dict = {
        "run_dir": str(run_dir),
        "repo_root": str(tmp_path / "repo"),
        "groups": entries,
    }
    if pr_context is not None:
        manifest["pr_context"] = pr_context
    manifest_path = run_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return run_dir, manifest_path


def test_default_config_path_belongs_to_code_review() -> None:
    assert cr.DEFAULT_CONFIG_PATH == Path.home() / ".config" / "code-review" / "config.json"
    assert cr.CONFIG_VERSION == 2
    assert cr.VALID_SLOTS == ("reviewer", "fact_checker")
    assert cr.NON_OSC_AGENTS == frozenset({"opencode", "custom"})


def test_save_and_load_config_per_harness_v2(tmp_path: Path) -> None:
    cfg = tmp_path / "nested" / "config.json"
    agy_profile = _make_profile(
        reviewer={"agent": "opencode", "model": "opencode-go/glm-5.3-flash"},
        fact_checker={"agent": "claude", "model": "haiku", "effort": "low"},
    )
    claude_profile = _make_profile(
        reviewer={"agent": "current", "model": "sonnet", "effort": "medium"},
        fact_checker={"agent": "current", "model": "haiku", "effort": "low"},
    )
    cr.save_config(agy_profile, cfg, harness="agy")
    cr.save_config(claude_profile, cfg, harness="claude")

    assert stat.S_IMODE(cfg.stat().st_mode) == 0o600
    assert cr.load_config(cfg, "agy") == agy_profile
    assert cr.load_config(cfg, "claude") == claude_profile
    assert cr.load_config(cfg, "opencode") is None
    assert sorted(cr.load_config_store(cfg)["profiles"].keys()) == ["agy", "claude"]

    raw = json.loads(cfg.read_text(encoding="utf-8"))
    assert raw["version"] == 2
    assert sorted(raw["profiles"].keys()) == ["agy", "claude"]

    # Non-v2 legacy file is cleanly ignored
    cfg.write_text(json.dumps(agy_profile), encoding="utf-8")
    assert cr.load_config(cfg, "agy") is None


@pytest.mark.parametrize(
    "bad",
    [
        "not-a-dict",
        {},
        # Missing one required slot
        {"reviewer": {"agent": "current", "model": "haiku", "effort": "low"}},
        # Unknown extra slot
        {**_make_profile(), "apply": {"agent": "current", "model": "haiku", "effort": "low"}},
        # Missing model on non-custom
        _make_profile(reviewer={"agent": "opencode"}),
        # Missing effort on current
        _make_profile(fact_checker={"agent": "current", "model": "haiku"}),
        # Invalid effort
        _make_profile(fact_checker={"agent": "current", "model": "haiku", "effort": "turbo"}),
        # Invalid agent
        _make_profile(reviewer={"agent": "unknown", "model": "x", "effort": "low"}),
        # Custom missing cmd
        _make_profile(reviewer={"agent": "custom"}),
    ],
)
def test_validate_profile_rejects_invalid_inputs(bad: object) -> None:
    with pytest.raises(ValueError):
        cr.validate_profile(bad)


def test_validate_profile_accepts_custom_slot() -> None:
    profile = _make_profile(
        reviewer={"agent": "custom", "cmd": ["my-reviewer", "--ro"]},
    )
    normalized = cr.validate_profile(profile)
    assert normalized["reviewer"] == {"agent": "custom", "cmd": ["my-reviewer", "--ro"]}


def test_analyze_delegation_native_vs_external() -> None:
    native = _make_profile(
        reviewer={"agent": "current", "model": "sonnet", "effort": "medium"},
        fact_checker={"agent": "current", "model": "haiku", "effort": "low"},
    )
    assert cr.analyze_delegation(native) == (False, [])
    assert cr.analyze_delegation(None) == (False, [])

    mixed = _make_profile(
        reviewer={"agent": "current", "model": "sonnet", "effort": "medium"},
        fact_checker={"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
    )
    assert cr.analyze_delegation(mixed) == (True, ["fact_checker"])

    assert cr.analyze_delegation(_make_profile()) == (True, ["reviewer"])


def test_discover_env_fast_path_and_with_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "config.json"
    agy_profile = _make_profile(
        reviewer={"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
        fact_checker={"agent": "claude", "model": "haiku", "effort": "low"},
    )
    claude_profile = _make_profile(
        reviewer={"agent": "current", "model": "sonnet", "effort": "medium"},
        fact_checker={"agent": "current", "model": "haiku", "effort": "low"},
    )
    cr.save_config(agy_profile, cfg, harness="agy")
    cr.save_config(claude_profile, cfg, harness="claude")

    bins = {
        "hc": "/usr/local/bin/hc",
        "opencode": "/Users/test/.opencode/bin/opencode",
        "claude": "/usr/local/bin/claude",
        "agy": None,
        "codex": None,
    }
    monkeypatch.setattr(cr.hd, "find_binary", lambda name: bins.get(name))
    monkeypatch.setenv("HC_TERMINAL_ID", "t91")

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

    # Fast-path when a saved profile exists: zero model subprocesses called
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(
            AssertionError(f"should not run subprocess in fast-path: {a}")
        ),
    )
    fast_agy = cr.discover_env(cfg, harness="agy")
    assert fast_agy["models_probed"] is False
    assert fast_agy["saved_config"] == agy_profile
    assert fast_agy["needs_delegate"] is True
    assert fast_agy["external_slots"] == ["reviewer", "fact_checker"]
    assert fast_agy["agents"]["opencode"]["models"] == []
    assert fast_agy["agents"]["opencode"]["model_efforts"] == {}
    assert fast_agy["agents"]["claude"]["efforts"] == ["low", "medium", "high", "xhigh", "max"]
    assert fast_agy["hc_templates"] == []

    monkeypatch.setattr(subprocess, "run", fake_run)

    env_agy = cr.discover_env(cfg, harness="agy", include_models=True)
    assert env_agy["models_probed"] is True
    assert env_agy["config_path"] == str(cfg)
    assert env_agy["current_harness"] == "agy"
    assert env_agy["all_harnesses"] == ["agy", "claude"]
    assert env_agy["saved_config"] == agy_profile
    assert env_agy["external_slots"] == ["reviewer", "fact_checker"]
    assert env_agy["hc_available"] is True
    assert env_agy["hc_terminal_id"] == "t91"
    assert env_agy["agents"]["opencode"]["efforts"] == ["low", "high", "max"]
    assert env_agy["agents"]["opencode"]["models"] == [
        "opencode-go/deepseek-v4.1-flash",
        "opencode-go/glm-5.3-flash",
    ]
    assert env_agy["hc_templates"] == ["claude-chat"]

    env_claude = cr.discover_env(cfg, harness="claude", include_models=True)
    assert env_claude["current_harness"] == "claude"
    assert env_claude["needs_delegate"] is False
    assert env_claude["external_slots"] == []


def test_cli_save_config_agy_rejects_current(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    profile = _make_profile(
        reviewer={"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
        fact_checker={"agent": "current", "model": "haiku", "effort": "low"},
    )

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
    assert saved_out["config"] == profile

    raw = json.loads(cfg.read_text(encoding="utf-8"))
    assert raw["version"] == 2
    assert sorted(raw["profiles"].keys()) == ["claude"]

    bad_profile = _make_profile(
        reviewer={"agent": "current", "model": "sonnet", "effort": "medium"},
        fact_checker={"agent": "claude", "model": "haiku", "effort": "low"},
    )
    agy_res = subprocess.run(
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
    assert agy_res.returncode == 2
    err = json.loads(agy_res.stderr)["error"]
    assert "current" in err and "agy" in err
    raw_after = json.loads(cfg.read_text(encoding="utf-8"))
    assert sorted(raw_after["profiles"].keys()) == ["claude"]


def test_launch_stage_review_and_fact_check_routing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "config.json"
    prompt_dir = tmp_path / "prompts"
    candidates_dir = tmp_path / "candidates"
    candidates_dir.mkdir()
    run_dir, manifest_path = _write_manifest(
        tmp_path,
        group_ids=[1, 2, 3],
        pr_context={
            "number": 42,
            "title": "Fix token refresh",
            "url": "https://github.com/acme/app/pull/42",
        },
    )
    run_tag = hashlib.sha1(run_dir.name.encode()).hexdigest()[:6]

    monkeypatch.setattr(
        cr.hd, "find_binary", lambda name: "/usr/local/bin/hc" if name == "hc" else None
    )
    monkeypatch.setattr(cr.hd, "probe_agent_efforts", lambda agents: ({}, {}))
    monkeypatch.setenv("HC_TERMINAL_ID", "t91")

    def run_stage(stage: str) -> tuple[int, dict]:
        rc = cr.main(
            [
                "--config",
                str(cfg),
                "--harness",
                "claude",
                "launch-stage",
                "--stage",
                stage,
                "--manifest",
                str(manifest_path),
                "--candidates-dir",
                str(candidates_dir),
                "--prompt-dir",
                str(prompt_dir),
                "--dry-run",
            ]
        )
        return rc, json.loads(capsys.readouterr().out)

    # Native-only profile: every group becomes a native subagent prompt
    cr.save_config(
        _make_profile(
            reviewer={"agent": "current", "model": "sonnet", "effort": "medium"},
            fact_checker={"agent": "current", "model": "haiku", "effort": "low"},
        ),
        cfg,
        harness="claude",
    )
    rc, out = run_stage("review")
    assert rc == 0, out
    assert out["stage"] == "review"
    assert out["harness"] == "claude"
    assert out["external"] == []
    assert len(out["native"]) == 3
    for item in out["native"]:
        assert item["stage"] == "review"
        assert item["slot"] == "reviewer"
        assert item["agent"] == "current"
        assert item["model"] == "sonnet"
        assert item["effort"] == "medium"
        assert item["bundle_path"] in item["prompt"]
        assert "PR #42: Fix token refresh (https://github.com/acme/app/pull/42)" in item["prompt"]
        assert "never run git checkout/reset or edit/write files" in item["prompt"]
        assert item["group_id"] in (1, 2, 3)

    # External-only profile: NON_OSC reviewer gets the reply-file transport footer
    cr.save_config(
        _make_profile(
            reviewer={"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
            fact_checker={"agent": "claude", "model": "haiku", "effort": "low"},
        ),
        cfg,
        harness="claude",
    )
    rc, out = run_stage("review")
    assert rc == 0, out
    assert out["native"] == []
    assert len(out["external"]) == 3
    by_group = {item["group_id"]: item for item in out["external"]}
    for gid in (1, 2, 3):
        item = by_group[gid]
        assert item["stage"] == "review"
        assert item["slot"] == "reviewer"
        assert item["terminal"] == f"cr-{run_tag}-r-g{gid}"
        assert len(item["terminal"]) <= 32
        assert cr.hd.HC_NAME_RE.match(item["terminal"])
        assert "herdr-delegate.mode=read-only" in item["cmd"]
        assert "herdr-delegate.role=worker" in item["cmd"]
        assert "herdr-delegate.task=reviewer" in item["cmd"]
        assert "address" not in item
        prompt_text = Path(item["prompt_file"]).read_text(encoding="utf-8")
        assert "Write your report to" in prompt_text
        assert "hc send t91" in prompt_text

    # Fact-check skips absent candidates and candidate files with no defect blocks
    (candidates_dir / "group-1.md").write_text(
        "\n".join(
            [
                "### F1 Null deref on refresh",
                "- **File:** app/auth.py:12",
                "- **Issue:** token may be None",
                "",
                "### F2 Missing error check",
                "- **File:** app/auth.py:40",
                "",
                "## Unverified Obligations",
                "- app/auth.py:9 [ambiguous-contract] — caller precondition unknown",
                "",
                "## Needs Manual Review",
                "- app/auth.py:12 [critical-path] — verify live token refresh",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (candidates_dir / "group-2.md").write_text("NO FINDINGS\n", encoding="utf-8")

    # Mixed profile: fact_checker stays native while the reviewer is external
    cr.save_config(
        _make_profile(
            reviewer={"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
            fact_checker={"agent": "current", "model": "haiku", "effort": "low"},
        ),
        cfg,
        harness="claude",
    )
    rc, out = run_stage("fact-check")
    assert rc == 0, out
    assert out["stage"] == "fact-check"
    assert out["external"] == []
    assert len(out["native"]) == 1
    assert out["native"][0]["slot"] == "fact_checker"
    assert out["native"][0]["group_id"] == 1
    native_prompt = out["native"][0]["prompt"]
    assert "### F1 Null deref on refresh" in native_prompt
    assert "### F2 Missing error check" in native_prompt
    assert "Unverified Obligations" not in native_prompt
    assert "Needs Manual Review" not in native_prompt

    # External-only fact-check stage: only group-1 has candidate defects
    cr.save_config(
        _make_profile(
            reviewer={"agent": "current", "model": "sonnet", "effort": "medium"},
            fact_checker={"agent": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
        ),
        cfg,
        harness="claude",
    )
    rc, out = run_stage("fact-check")
    assert rc == 0, out
    assert out["native"] == []
    assert [item["group_id"] for item in out["external"]] == [1]
    fc = out["external"][0]
    assert fc["slot"] == "fact_checker"
    assert fc["terminal"] == f"cr-{run_tag}-fc-g1"
    assert len(fc["terminal"]) <= 32
    assert "herdr-delegate.task=fact_checker" in fc["cmd"]
    fc_prompt = Path(fc["prompt_file"]).read_text(encoding="utf-8")
    assert "### F1 Null deref on refresh" in fc_prompt
    assert "### F2 Missing error check" in fc_prompt
    assert "Unverified Obligations" not in fc_prompt
    assert "Needs Manual Review" not in fc_prompt
    assert "Write your report to" in fc_prompt
