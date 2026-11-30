#!/usr/bin/env python3
"""Fake `claude` for test_run.py. Never calls any model or network.

It logs every call as one JSON line to $FAKE_CLAUDE_LOG, prints a stream-json
transcript and writes the deliverable where the prompt (or an --add-dir) says.

Behaviour comes from $FAKE_CLAUDE_BEHAVIOR (JSON):
  {"cost": 0.25, "rules": [{"match": "<substring of run id>", "mode": "<mode>"}]}
modes: ok (default), empty, empty_once, error, noreport, badreport, slow,
       contam_manifest, contam_runs, contam_repo (value in "repo").
"""

import json
import os
import re
import sys
import time
from pathlib import Path

REPORT = """# Plan review

## Paraphrase (comprehension)
A fake paraphrase.

## Blocker
### 1. Fake finding
- **Finding:** "Create `a.py`" is vague.

## Major
none

## Nit
none

## Zoom-out searches
rg a -> nothing

## Applied
none
"""
PLAN = "# Plan: fake\n\n## Task Table\n| task | effort | model | owns | depends on | group |\n|---|---|---|---|---|---|\n"


MODEL_IDS = {"sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5", "haiku": "claude-haiku-5-5"}


def option_values(argv, flag):
    """Values after `flag` up to the next `--option` (variadic flags)."""
    if flag not in argv:
        return []
    out = []
    for a in argv[argv.index(flag) + 1 :]:
        if a.startswith("--"):
            break
        out.append(a)
    return out


def single(argv, flag):
    vals = option_values(argv, flag)
    return vals[0] if vals else None


def pick_mode(run_id, behavior, prior_calls):
    mode = "ok"
    for rule in behavior.get("rules", []):
        if rule["match"] in run_id:
            mode = rule["mode"]
            break
    if mode == "empty_once":
        mode = "empty" if prior_calls == 0 else "ok"
    return mode


def emit(ev):
    print(json.dumps(ev), flush=True)


def tool_use(i, name, inp, parent=None):
    return {
        "type": "assistant",
        "parent_tool_use_id": parent,
        "message": {
            "id": f"msg_tool_{i}",
            "model": "claude-sonnet-5-5",
            "content": [
                {"type": "tool_use", "id": f"tu_{i}", "name": name, "input": inp}
            ],
            "usage": {
                "input_tokens": 1,
                "output_tokens": 1,
                "cache_read_input_tokens": 1,
                "cache_creation_input_tokens": 1,
            },
        },
    }


USAGE_MAIN = {
    "input_tokens": 100,
    "output_tokens": 200,
    "cache_read_input_tokens": 300,
    "cache_creation_input_tokens": 400,
}
USAGE_SUB = {
    "input_tokens": 10,
    "output_tokens": 20,
    "cache_read_input_tokens": 30,
    "cache_creation_input_tokens": 40,
}


def assistant(mid, model, usage, parent=None):
    return {
        "type": "assistant",
        "parent_tool_use_id": parent,
        "message": {"id": mid, "model": model, "content": [], "usage": usage},
    }


def bad_read(mode, runs_dir):
    """The tool_use input of a contaminating Read, or None."""
    if mode == "contam_manifest":
        return {"file_path": "/x/y/manifest.json"}
    if mode == "contam_runs" and runs_dir:
        return {"file_path": f"{Path(runs_dir).parent}/pre-other-base-r1/report.md"}
    if mode == "contam_repo":
        repo = os.environ.get("FAKE_CLAUDE_REPO", "/home/dobraga/src/dotfiles")
        return {"file_path": repo + "/README.md"}
    return None


def emit_stream(model, run_id, runs_dir, mode):
    emit({"type": "system", "subtype": "init", "model": model})
    n = 0
    if runs_dir:  # a Write to its own run dir is not contamination
        n += 1
        emit(tool_use(n, "Write", {"file_path": f"{runs_dir}/report.md", "content": "x"}))
    bad = bad_read(mode, runs_dir)
    if bad is not None:
        n += 1
        emit(tool_use(n, "Read", bad))
    if "-three-" in run_id:
        n += 1
        emit(tool_use(n, "Task", {"subagent_type": "Explore"}))
        emit(assistant("msg_sub", "claude-haiku-5-5", USAGE_SUB, parent=f"tu_{n}"))
    # the same assistant message streamed twice must be counted once
    for _ in range(2):
        emit(assistant("msg_main", model, USAGE_MAIN))


def write_deliverable(model, prompt, run_id, pr_dir, mode):
    if mode == "noreport":
        return
    if "opus" in model:  # part C: write the plan where the prompt says
        m = re.search(r"Write exactly one file: (\S+\.md)", prompt)
        assert m, "planner prompt names no file"
        Path(m.group(1)).parent.mkdir(parents=True, exist_ok=True)
        Path(m.group(1)).write_text(PLAN)
        return
    text = "# Plan review\n\n## Blocker\n" if mode == "badreport" else REPORT
    if pr_dir and "-three-" in run_id:
        (Path(pr_dir) / "round-1.md").write_text(text)
        return
    m = re.search(r"plan-review: ([^`\s]+)", prompt)
    assert m, "prompt names no report path"
    Path(m.group(1)).write_text(text)


def emit_result(cost):
    emit(
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "duration_ms": 1234,
            "result": "done",
            "total_cost_usd": cost,
            "usage": USAGE_MAIN,
            "modelUsage": {
                "claude-sonnet-5-5": {
                    "inputTokens": 100,
                    "outputTokens": 200,
                    "cacheReadInputTokens": 300,
                    "cacheCreationInputTokens": 400,
                },
                "claude-haiku-5-5": {
                    "inputTokens": 10,
                    "outputTokens": 20,
                    "cacheReadInputTokens": 30,
                    "cacheCreationInputTokens": 40,
                },
            },
        }
    )


def log_call(run_id, argv):
    """Append this call to $FAKE_CLAUDE_LOG; return how many earlier calls the run had."""
    log = os.environ.get("FAKE_CLAUDE_LOG")
    if not log:
        return 0
    prior = 0
    if Path(log).exists():
        prior = sum(
            1 for ln in Path(log).read_text().splitlines() if json.loads(ln)["run_id"] == run_id
        )
    with open(log, "a") as f:
        f.write(json.dumps({"run_id": run_id, "argv": argv, "cwd": os.getcwd()}) + "\n")
    return prior


def main():
    argv = sys.argv[1:]
    if argv == ["--version"]:
        print("9.9.9 (fake)")
        return 0
    prompt = argv[argv.index("-p") + 1]
    model = MODEL_IDS.get(single(argv, "--model"), single(argv, "--model"))
    add_dirs = option_values(argv, "--add-dir")
    runs_dir = next((d for d in add_dirs if "/runs/" in d), None)
    pr_dir = next((d for d in add_dirs if "/plan-review/" in d), None)
    run_id = Path(runs_dir).name if runs_dir else Path(os.getcwd()).name
    behavior = json.loads(os.environ.get("FAKE_CLAUDE_BEHAVIOR") or "{}")
    mode = pick_mode(run_id, behavior, log_call(run_id, argv))
    if mode == "empty":
        return 0
    if mode == "error":
        print("fake claude error", file=sys.stderr)
        emit({"type": "system", "subtype": "init", "model": model})
        return 1
    if mode == "slow":
        time.sleep(60)
        return 0
    emit_stream(model, run_id, runs_dir, mode)
    write_deliverable(model, prompt, run_id, pr_dir, mode)
    emit_result(behavior.get("cost", 0.25))
    return 0


if __name__ == "__main__":
    sys.exit(main())
