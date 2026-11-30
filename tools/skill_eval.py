#!/usr/bin/env python3
"""Trigger evals for skills: does a prompt make Claude invoke the skill?

Cases live in skills/<name>/evals/triggers.jsonl, one JSON object per line:
  {"prompt": "...", "should_trigger": true}

Each prompt runs headless (`claude -p`, only the Skill tool enabled); the run is
stopped at the first tool call. A case passes when "the skill was invoked"
equals should_trigger. Exit 1 when any skill is under --threshold.

  skill_eval.py [name ...] [--threshold 0.8] [--model haiku] [--jobs 4] [--runs 3] [--json]
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"
CLAUDE = os.environ.get("CLAUDE_BIN", str(Path.home() / ".local/bin/claude"))


def load_cases(sdir: Path, name: str) -> list[dict]:
    f = sdir / name / "evals" / "triggers.jsonl"
    if not f.is_file():
        return []
    cases = []
    for n, line in enumerate(f.read_text().splitlines(), 1):
        if not line.strip():
            continue
        c = json.loads(line)
        if not isinstance(c.get("prompt"), str) or not isinstance(
            c.get("should_trigger"), bool
        ):
            raise TypeError(f"{f}:{n}: need str 'prompt' and bool 'should_trigger'")
        cases.append(c)
    return cases


def first_tool_use(event: dict) -> dict | None:
    if event.get("type") != "assistant":
        return None
    for block in (event.get("message") or {}).get("content") or []:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            return block
    return None


def skills_called(events) -> list[str]:
    """Skill invoked by the first tool call in stream-json events (empty if none)."""
    for ev in events:
        block = first_tool_use(ev)
        if block is None:
            continue
        skill = (block.get("input") or {}).get("skill")
        if block.get("name") == "Skill" and isinstance(skill, str):
            return [skill]
        return []  # first tool call decides
    return []


def run_claude(prompt: str, model: str, timeout: int = 120) -> list[str]:
    """Run one headless prompt; return skills invoked by its first tool call."""
    cmd = [
        CLAUDE, "-p", prompt, "--output-format", "stream-json", "--verbose",
        "--tools", "Skill", "--model", model, "--no-session-persistence",
    ]  # fmt: skip
    events = []
    with tempfile.TemporaryDirectory() as cwd:
        proc = subprocess.Popen(  # noqa: S603
            cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
        )
        try:
            for line in proc.stdout or ():
                try:
                    events.append(json.loads(line))
                except ValueError:
                    continue
                if first_tool_use(events[-1]):
                    break  # decision made; do not let the tool run
        finally:
            proc.kill()
            proc.wait(timeout=timeout)
    return skills_called(events)


def score(name: str, cases: list[dict], runner) -> dict:
    tp = fp = fn = tn = 0
    failures = []
    for c in cases:
        fired = name in runner(c["prompt"])
        want = c["should_trigger"]
        tp += fired and want
        fp += fired and not want
        fn += (not fired) and want
        tn += (not fired) and not want
        if fired != want:
            failures.append({"prompt": c["prompt"], "should_trigger": want})
    n = len(cases)
    return {
        "skill": name,
        "cases": n,
        "precision": tp / (tp + fp) if tp + fp else 1.0,
        "recall": tp / (tp + fn) if tp + fn else 1.0,
        "accuracy": (tp + tn) / n if n else 1.0,
        "failures": failures,
    }


def evaluate(sdir: Path, names: list[str], runner, jobs: int = 4) -> list[dict]:
    todo = [(n, load_cases(sdir, n)) for n in names]
    todo = [(n, c) for n, c in todo if c]
    with ThreadPoolExecutor(jobs) as ex:
        return list(ex.map(lambda t: score(t[0], t[1], runner), todo))


def majority(runner, runs: int):
    """Wrap a runner: a skill counts as invoked when it fires in more than half the runs."""
    if runs <= 1:
        return runner

    def run(prompt: str) -> list[str]:
        seen = [s for _ in range(runs) for s in set(runner(prompt))]
        return [s for s in set(seen) if seen.count(s) * 2 > runs]

    return run


def commit_of(sdir: Path, name: str) -> str | None:
    """Short hash of the last commit touching the skill (None outside git)."""
    try:
        out = subprocess.run(  # noqa: S603
            ["git", "log", "-1", "--format=%h", "--", f"{name}"],  # noqa: S607
            cwd=sdir, capture_output=True, text=True, timeout=10, check=False,
        ).stdout.strip()  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return None
    return out or None


def save_results(sdir: Path, results: list[dict]) -> None:
    """Merge latest scores into skills/.evals.json (read by skill_usage.py report)."""
    f = sdir / ".evals.json"
    try:
        data = json.loads(f.read_text())
    except (OSError, ValueError):
        data = {}
    at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for r in results:
        data[r["skill"]] = {
            "precision": round(r["precision"], 3),
            "recall": round(r["recall"], 3),
            "cases": r["cases"],
            "at": at,
            "commit": commit_of(sdir, r["skill"]),
        }
    tmp = f.with_name(f".evals.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, f)


def print_report(results: list[dict], bad: list[dict]) -> None:
    for r in results:
        mark = "FAIL" if r in bad else "ok  "
        print(
            f"{mark} {r['skill']:<20} n={r['cases']} "
            f"precision={r['precision']:.2f} recall={r['recall']:.2f}"
        )
        for f in r["failures"]:
            want = "should trigger" if f["should_trigger"] else "should NOT trigger"
            print(f"       {want}: {f['prompt']}")
    if not results:
        print("no evals found (skills/<name>/evals/triggers.jsonl)")


def main(argv=None, runner=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--threshold", type=float, default=0.8)
    ap.add_argument("--model", default="haiku")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--runs", type=int, default=3, help="samples per case (majority)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    sdir = Path(os.environ.get("SKILLS_DIR", SKILLS))
    names = args.names or sorted(
        p.name for p in sdir.iterdir() if (p / "evals" / "triggers.jsonl").is_file()
    )
    runner = runner or (lambda prompt: run_claude(prompt, args.model))
    results = evaluate(sdir, names, majority(runner, args.runs), args.jobs)
    save_results(sdir, results)
    bad = [r for r in results if min(r["precision"], r["recall"]) < args.threshold]
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print_report(results, bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
