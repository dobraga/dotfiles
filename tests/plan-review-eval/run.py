#!/usr/bin/env python3
"""Run the plan-review eval headless: part A/B (3 arms per case) and part C (planner).

Usage: python3 -I run.py {pilot|full} --out OUT --cost-source {result|stream}
                         [--claude ~/.local/bin/claude] [--cap-usd 300] [--runs 3]

Exit codes: 0 ok, 2 refused (no OUT/manifest.json, no --cost-source, bad args),
3 stopped by a D9 rule (OUT/STOPPED.md written; ask the user, never raise the cap alone).
stdlib only. Resumable: `full` skips run ids whose meta.json is `ok`.
"""

import argparse
import concurrent.futures
import contextlib
import datetime
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

QUOTE = (
    "In each finding's `- **Finding:**` bullet, quote the exact plan text the "
    "finding is about."
)
AB_ARMS = ("base", "one", "three")
C_VERSIONS = ("before", "after")
D3_FLAGS = [
    "--settings",
    '{"disableAllHooks":true}',
    "--strict-mcp-config",
    "--disable-slash-commands",
    "--output-format",
    "stream-json",
    "--verbose",
    "--permission-mode",
    "acceptEdits",
]
ALLOWED_TOOLS = [
    "Read",
    "Grep",
    "Glob",
    "Write",
    "Bash(ls:*)",
    "Bash(test:*)",
    "Bash(rg:*)",
    "Bash(find:*)",
    "Bash(wc:*)",
    "Bash(head:*)",
]
TIMEOUTS = {"ab": 1800, "c": 2400}  # seconds per attempt
BUDGET_USD = {"ab": "4", "c": "8"}  # --max-budget-usd per attempt
ACK_COST = {"base": 0.18, "one": 0.22, "three": 0.36, "planner": 1.2}  # v1 measured means (D6)
PILOT_CASES = ("H3-missing-path", "P2-dup-utility")
PILOT_TASK = "C1"
FINISHED = ("ok", "not run", "contaminated")
RATE_BATCHES = 10  # D9: rate rule applies after 10+ batches
RATE_LIMIT = 0.15
TOKEN_KEYS = ("input", "output", "cache_read", "cache_creation")
STREAM_USAGE = {
    "input": "input_tokens",
    "output": "output_tokens",
    "cache_read": "cache_read_input_tokens",
    "cache_creation": "cache_creation_input_tokens",
}
MODEL_USAGE = {
    "input": "inputTokens",
    "output": "outputTokens",
    "cache_read": "cacheReadInputTokens",
    "cache_creation": "cacheCreationInputTokens",
}


class Stop(Exception):
    """A D9 stop rule fired."""

    def __init__(self, reason, details=None):
        super().__init__(reason)
        self.reason = reason
        self.details = details or {}


def runtime_dir():
    return Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp")


def utc_now():
    return datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def group_of(meta_or_spec):
    """Cost/rate group: base, one, three or planner."""
    if meta_or_spec["part"] == "c":
        return "planner"
    return (
        meta_or_spec["arm_or_version"]
        if "arm_or_version" in meta_or_spec
        else meta_or_spec["arm"]
    )


# ---------------------------------------------------------------- prompts


def fill(template, values):
    """Single-pass {NAME} substitution, so braces inside substituted text are inert."""
    return re.sub(
        r"\{([A-Z]+)\}",
        lambda m: values[m.group(1)] if m.group(1) in values else m.group(0),
        template,
    )


def load_prompt(name):
    return (HERE / "prompts" / f"{name}.md").read_text(encoding="utf-8").rstrip("\n")


# ---------------------------------------------------------------- specs


def make_ab_spec(case, arm, n, prefix="pre"):
    return {
        "run_id": f"{prefix}-{case['id']}-{arm}-r{n}",
        "part": "ab",
        "case_or_task": case["id"],
        "arm": arm,
        "run": n,
        "snapshot": case["snapshot"],
        "src": case["plan_path"],
    }


def make_c_spec(task, version, n, prefix="pre"):
    return {
        "run_id": f"{prefix}-{task['id']}-{version}-r{n}",
        "part": "c",
        "case_or_task": task["id"],
        "arm": version,
        "run": n,
        "snapshot": task["snapshot"],
        "src": task["task_path"],
    }


def ab_batch(case, n, prefix="pre"):
    return [make_ab_spec(case, arm, n, prefix) for arm in AB_ARMS]


def c_batch(task, n, prefix="pre"):
    return [make_c_spec(task, v, n, prefix) for v in C_VERSIONS]


def run_prefix(manifest):
    return manifest.get("run_prefix") or "pre"


def known_run_ids(manifest, runs, prefix):
    """D6: every A/B and C run id the manifest and --runs can produce."""
    ids = set()
    for case in manifest["cases"]:
        for arm in AB_ARMS:
            for n in range(1, runs + 1):
                ids.add(f"{prefix}-{case['id']}-{arm}-r{n}")
    for task in manifest["c_tasks"]:
        for v in C_VERSIONS:
            for n in range(1, runs + 1):
                ids.add(f"{prefix}-{task['id']}-{v}-r{n}")
    return ids


def full_batches(manifest, runs):
    batches = []
    prefix = run_prefix(manifest)
    for case in sorted(manifest["cases"], key=lambda c: c["id"]):
        for n in range(1, runs + 1):
            batches.append(ab_batch(case, n, prefix))
    for task in sorted(manifest["c_tasks"], key=lambda t: t["id"]):
        for n in range(1, runs + 1):
            batches.append(c_batch(task, n, prefix))
    random.Random(manifest["seed"]).shuffle(batches)
    return batches


def pilot_batches(manifest):
    cases = {c["id"]: c for c in manifest["cases"]}
    tasks = {t["id"]: t for t in manifest["c_tasks"]}
    pilot = manifest.get("pilot") or {}
    pilot_cases = tuple(pilot.get("cases") or PILOT_CASES)
    pilot_task = pilot.get("task") or PILOT_TASK
    prefix = run_prefix(manifest)
    missing = [i for i in pilot_cases if i not in cases]
    if pilot_task not in tasks:
        missing.append(pilot_task)
    if missing:
        raise ValueError(f"pilot ids not in the manifest: {missing}")
    return [ab_batch(cases[i], 1, prefix) for i in pilot_cases] + [
        c_batch(tasks[pilot_task], 1, prefix)
    ]


# ---------------------------------------------------------------- one attempt


def work_dir(out, spec):
    return out / "c" / "work" / spec["run_id"]


def plan_review_dir(spec):
    return runtime_dir() / "plan-review" / spec["run_id"]


def ensure_dirs(out, spec):
    """The four --add-dir dirs (A/B), plus the plan copy (read-only)."""
    rid = spec["run_id"]
    (out / "runs" / rid).mkdir(parents=True, exist_ok=True)
    if spec["part"] == "c":
        return
    plan_dir = out / "plans" / rid
    plan = plan_dir / f"plan-{rid}.md"
    if not plan.exists():
        plan_dir.mkdir(parents=True, exist_ok=True)
        plan.write_bytes(Path(spec["src"]).read_bytes())
        os.chmod(plan, 0o444)
        os.chmod(plan_dir, 0o555)
    plan_review_dir(spec).mkdir(parents=True, exist_ok=True)


def rmtree_force(path):
    path = Path(path)
    if not path.exists():
        return
    for dirpath, dirnames, filenames in os.walk(path):
        for n in dirnames + filenames:
            p = Path(dirpath) / n
            if not p.is_symlink():
                os.chmod(p, p.stat().st_mode | 0o200 | (0o100 if p.is_dir() else 0))
    os.chmod(path, path.stat().st_mode | 0o700)
    shutil.rmtree(path)


def reset_outputs(out, spec):
    run_dir = out / "runs" / spec["run_id"]
    for name in ("report.md", "plan.md"):
        (run_dir / name).unlink(missing_ok=True)
    if spec["part"] == "ab":
        d = plan_review_dir(spec)
        rmtree_force(d)
        d.mkdir(parents=True)
    else:
        w = work_dir(out, spec)
        rmtree_force(w)
        shutil.copytree(spec["snapshot"], w, symlinks=True)
        subprocess.run(["chmod", "-R", "u+w", str(w)], check=True)


def build_command(ctx, spec):
    out, rid = ctx["out"], spec["run_id"]
    frozen = out / "frozen"
    claude = ctx["claude"]
    if spec["part"] == "ab":
        plan = out / "plans" / rid / f"plan-{rid}.md"
        report = out / "runs" / rid / "report.md"
        values = {
            "PLAN": str(plan),
            "REPO": spec["snapshot"],
            "FROZEN": str(frozen),
            "REPORT": str(report),
            "QUOTE": QUOTE,
        }
        prompt = fill(
            load_prompt(
                {"base": "baseline", "one": "one-goldfish", "three": "three-goldfish"}[
                    spec["arm"]
                ]
            ),
            values,
        )
        cmd = [
            claude,
            "-p",
            prompt,
            "--model",
            "sonnet",
            "--effort",
            "medium",
            *D3_FLAGS,
            "--max-budget-usd",
            BUDGET_USD["ab"],
        ]
        if ctx["cost_source"] == "result":
            cmd.append("--no-session-persistence")
        if spec["arm"] == "base":
            cmd += ["--disallowedTools", "Agent"]
        cmd += [
            "--add-dir",
            str(frozen),
            str(out / "plans" / rid),
            str(out / "runs" / rid),
            str(plan_review_dir(spec)),
        ]
        cmd += ["--allowedTools", *ALLOWED_TOOLS]
        if spec["arm"] != "base":
            cmd.append("Agent")
        return cmd, spec["snapshot"]
    work = work_dir(out, spec)
    skill = frozen / f"plan-tasks-{spec['arm']}.md"
    values = {
        "SKILL": str(skill),
        "WORK": str(work),
        "ID": spec["case_or_task"],
        "TASK": Path(spec["src"]).read_text(encoding="utf-8").strip("\n"),
    }
    prompt = fill(load_prompt("planner"), values)
    cmd = [
        claude,
        "-p",
        prompt,
        "--model",
        "opus",
        "--effort",
        "high",
        *D3_FLAGS,
        "--max-budget-usd",
        BUDGET_USD["c"],
    ]
    if ctx["cost_source"] == "result":
        cmd.append("--no-session-persistence")
    cmd += [
        "--disallowedTools",
        "Agent",
        "--add-dir",
        str(frozen),
        "--allowedTools",
        *ALLOWED_TOOLS,
        "Edit",
    ]
    return cmd, str(work)


# ---------------------------------------------------------------- stream parsing


def _absorb_assistant(res, ev, i):
    msg = ev.get("message") or {}
    if isinstance(msg.get("model"), str) and not msg["model"].startswith("<"):
        res["models"].add(msg["model"])
    if isinstance(msg.get("usage"), dict):
        # one assistant message is streamed as several lines with the same id
        res["usage"][msg.get("id") or f"line{i}"] = msg["usage"]
    for block in msg.get("content") or []:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            res["tool_inputs"].append(json.dumps(block.get("input"), ensure_ascii=False))


def parse_stream(path):
    """Read stream.jsonl: result event, deduped assistant usage, models, tool_use inputs."""
    res = {"events": 0, "result": None, "usage": {}, "models": set(), "tool_inputs": []}
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return res
    for i, line in enumerate(lines):
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        res["events"] += 1
        t = ev.get("type")
        if t == "result":
            res["result"] = ev
        elif t == "system" and isinstance(ev.get("model"), str):
            res["models"].add(ev["model"])
        elif t == "assistant":
            _absorb_assistant(res, ev, i)
    return res


def _tokens_from_result(result):
    """Token totals from the result event (modelUsage, else usage), or None."""
    mu = result.get("modelUsage")
    if isinstance(mu, dict) and mu:
        return {
            k: sum(int((v or {}).get(MODEL_USAGE[k], 0) or 0) for v in mu.values())
            for k in TOKEN_KEYS
        }
    if isinstance(result.get("usage"), dict):
        return {k: int(result["usage"].get(STREAM_USAGE[k], 0) or 0) for k in TOKEN_KEYS}
    return None


def _tokens_from_stream(parsed):
    tokens = dict.fromkeys(TOKEN_KEYS, 0)
    for u in parsed["usage"].values():
        for k in TOKEN_KEYS:
            tokens[k] += int(u.get(STREAM_USAGE[k], 0) or 0)
    return tokens


def usage_of(parsed, cost_source):
    """-> (cost_usd, tokens, models). Cost is result.total_cost_usd in both modes (in
    `stream` mode it excludes subagents; the token sum over the stream is the figure)."""
    r = parsed["result"] or {}
    cost = r.get("total_cost_usd")
    cost = float(cost) if isinstance(cost, (int, float)) else 0.0
    models = set(parsed["models"])
    if isinstance(r.get("modelUsage"), dict):
        models |= set(r["modelUsage"])
    tokens = _tokens_from_result(r) if cost_source == "result" else None
    return cost, tokens or _tokens_from_stream(parsed), sorted(models)


def _other_run_dir(text, roots, run_id, known_ids):
    """D6: the first run-dir reference under a root that is not this run's own dir."""
    others = known_ids - {run_id}
    for root in roots:
        pat = re.escape(root) + r"(?![A-Za-z0-9_.-])(?:/([A-Za-z0-9-]*))?"
        for m in re.finditer(pat, text):
            tok = m.group(1) or ""
            nxt = text[m.end() : m.end() + 1]
            if tok == run_id:
                continue
            if tok == "" or nxt in ("*", "?", "[") or any(
                i.startswith(tok) for i in others
            ):
                return tok or root
    return None


def contamination(tool_inputs, roots, run_id, known_ids, repo_paths):
    """D6: a tool_use input naming the manifest, corpus, cases, another run's dir or a source repo."""
    for text in tool_inputs:
        for needle in ("manifest.json", "corpus.json", "/cases/"):
            if needle in text:
                return f"tool_use input contains {needle!r}"
        for repo in repo_paths:
            if repo in text:
                return f"tool_use input names source repo {repo}"
        other = _other_run_dir(text, roots, run_id, known_ids)
        if other is not None:
            return f"tool_use input names another run dir ({other})"
    return None


def contamination_roots(out):
    """Dirs whose children are other runs' data: runs/, plans/ and the arm-3 plan-review dir."""
    roots = []
    for base in (out, out.resolve()):
        roots += [str(base / "runs"), str(base / "plans")]
    roots.append(str(runtime_dir() / "plan-review"))
    return list(dict.fromkeys(roots))


def report_problem(path):
    p = Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        return "missing report"
    t = p.read_text(encoding="utf-8", errors="replace")
    missing = [
        h for h in ("Blocker", "Major", "Nit") if not re.search(rf"^## {h}\b", t, re.M)
    ]
    return f"report lacks headings: {', '.join(missing)}" if missing else None


def _spawn(cmd, cwd, stream, stderr, timeout):
    """-> (exit_code, timed_out, spawn_error). stdout goes straight to the stream file."""
    try:
        with open(stream, "wb") as so, open(stderr, "wb") as se:
            p = subprocess.Popen(
                cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=so, stderr=se,
                start_new_session=True,
            )
            try:
                return p.wait(timeout=timeout), False, None
            except subprocess.TimeoutExpired:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(p.pid, signal.SIGKILL)
                p.wait()
                return None, True, None
    except OSError as e:
        return None, False, str(e)


def _collect_output(out, spec, run_dir):
    """Copy the deliverable into the run dir; return a problem string or ''."""
    if spec["part"] == "ab":
        if spec["arm"] == "three":
            src = plan_review_dir(spec) / "round-1.md"
            if src.is_file():
                shutil.copyfile(src, run_dir / "report.md")  # copied, never moved
        return report_problem(run_dir / "report.md") or ""
    src = work_dir(out, spec) / "docs" / "tasks" / f"plan-eval-{spec['case_or_task']}.md"
    if src.is_file() and src.stat().st_size > 0:
        shutil.copyfile(src, run_dir / "plan.md")
        return ""
    return "missing plan"


def _process_problem(parsed, rc, timed_out, spawn_error, timeout):
    if spawn_error:
        return f"could not start claude: {spawn_error}"
    if timed_out:
        return f"timeout after {timeout}s"
    if rc != 0:
        return f"exit code {rc}"
    if parsed["events"] == 0:
        return "empty output"
    if parsed["result"] is None:
        return "no result event"
    if parsed["result"].get("is_error"):
        why = parsed["result"].get("subtype") or parsed["result"].get("result") or ""
        return "result is_error: " + str(why)[:200]
    return ""


def attempt_once(ctx, spec, attempt):
    out, rid = ctx["out"], spec["run_id"]
    run_dir = out / "runs" / rid
    stream = run_dir / "stream.jsonl"
    if attempt > 1 and stream.exists():
        stream.replace(run_dir / f"stream.attempt{attempt - 1}.jsonl")
    reset_outputs(out, spec)
    cmd, cwd = build_command(ctx, spec)
    timeout = TIMEOUTS[spec["part"]]
    rc, timed_out, spawn_error = _spawn(
        cmd, cwd, stream, run_dir / f"stderr.attempt{attempt}.log", timeout
    )
    parsed = parse_stream(stream)
    cost, tokens, models = usage_of(parsed, ctx["cost_source"])
    reason = _process_problem(parsed, rc, timed_out, spawn_error, timeout)
    if not reason:
        reason = _collect_output(out, spec, run_dir)
    return {
        "exit_code": rc,
        "cost": cost,
        "tokens": tokens,
        "models": models,
        "duration_ms": int((parsed["result"] or {}).get("duration_ms") or 0),
        "contaminated": contamination(
            parsed["tool_inputs"], ctx["roots"], rid, ctx["known_ids"], ctx["repo_paths"]
        ),
        "ok": not reason,
        "reason": reason,
    }


def run_one(ctx, spec):
    out, rid = ctx["out"], spec["run_id"]
    started = utc_now()
    t0 = time.monotonic()
    cost, duration_ms, exit_code = 0.0, 0, None
    tokens = {k: 0 for k in TOKEN_KEYS}
    models = set()
    status, reason, attempts = "not run", "", 0
    try:
        ensure_dirs(out, spec)
        for attempt in (1, 2):
            attempts = attempt
            r = attempt_once(ctx, spec, attempt)
            cost += r["cost"]
            duration_ms += r["duration_ms"]
            exit_code = r["exit_code"]
            models |= set(r["models"])
            for k in TOKEN_KEYS:
                tokens[k] += r["tokens"][k]
            if r["contaminated"]:  # excluded, not retried
                status, reason = "contaminated", r["contaminated"]
                break
            if r["ok"]:
                status, reason = "ok", ""
                break
            reason = r["reason"]
    except Exception as e:  # keep an unattended run alive; the run is listed as not run
        status, reason = "not run", f"runner exception: {type(e).__name__}: {e}"
    meta = {
        "run_id": rid,
        "part": spec["part"],
        "case_or_task": spec["case_or_task"],
        "arm_or_version": spec["arm"],
        "run": spec["run"],
        "status": status,
        "attempts": attempts,
        "reason": reason,
        "wall_s": round(time.monotonic() - t0, 3),
        "duration_ms": duration_ms,
        "cost_usd": round(cost, 6),
        "tokens": tokens,
        "models": sorted(models),
        "exit_code": exit_code,
        "started_utc": started,
    }
    run_dir = out / "runs" / rid
    run_dir.mkdir(parents=True, exist_ok=True)
    tmp = run_dir / "meta.json.tmp"
    tmp.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, run_dir / "meta.json")
    log(
        f"{rid}: {status} attempts={attempts} cost={cost:.3f}"
        + (f" ({reason})" if reason else "")
    )
    return meta


# ---------------------------------------------------------------- stats and stop rules

def log(msg):
    print(f"[{utc_now()}] {msg}", flush=True)


def load_metas(out):
    metas = []
    for f in sorted((out / "runs").glob("*/meta.json")):
        try:
            metas.append(json.loads(f.read_text(encoding="utf-8")))
        except ValueError:
            continue
    return metas


def spent_usd(metas):
    return sum(float(m.get("cost_usd") or 0) for m in metas)


def mean_costs(metas):
    """Mean cost per group over ok runs, falling back to the D9 [ACK] estimates."""
    means = dict(ACK_COST)
    by = {}
    for m in metas:
        if m.get("status") == "ok":
            by.setdefault(group_of(m), []).append(float(m.get("cost_usd") or 0))
    for g, v in by.items():
        means[g] = sum(v) / len(v)
    return means


def is_ok(out, run_id):
    try:
        return (
            json.loads((out / "runs" / run_id / "meta.json").read_text())["status"]
            == "ok"
        )
    except (OSError, ValueError, KeyError):
        return False


def check_before_batch(ctx, todo):
    metas = load_metas(ctx["out"])
    spent = spent_usd(metas)
    means = mean_costs(metas)
    est = sum(means[group_of(s)] for s in todo)
    if spent + est > ctx["cap_usd"]:
        raise Stop(
            f"cap: spent {spent:.2f} + projected batch {est:.2f} USD exceeds the cap "
            f"{ctx['cap_usd']:.2f} USD",
            {
                "projected_batch_usd": round(est, 4),
                "batch": [s["run_id"] for s in todo],
            },
        )


def check_rates(ctx):
    by = {}
    for m in load_metas(ctx["out"]):
        if m.get("status") in FINISHED:
            by.setdefault(m["arm_or_version"], []).append(m["status"])
    for arm, sts in sorted(by.items()):
        if len(sts) >= RATE_BATCHES:
            rate = sts.count("not run") / len(sts)
            if rate > RATE_LIMIT:
                raise Stop(
                    f"not-run rate of arm {arm} is {rate:.0%} over {len(sts)} runs (limit "
                    f"{RATE_LIMIT:.0%})",
                    {"arm": arm, "not_run_rate": round(rate, 4)},
                )


def run_batches(ctx, batches):
    for batch in batches:
        todo = [s for s in batch if not is_ok(ctx["out"], s["run_id"])]
        if not todo:
            continue
        check_before_batch(ctx, todo)
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(todo)) as ex:
            list(ex.map(lambda s: run_one(ctx, s), todo))
        check_rates(ctx)


def pilot_summary(ctx, batches, manifest, runs):
    out = ctx["out"]
    ids = {s["run_id"] for b in batches for s in b}
    metas = load_metas(out)
    pilot = [m for m in metas if m["run_id"] in ids]
    means = {}
    count = {}
    for g in ("base", "one", "three", "planner"):
        costs = [float(m["cost_usd"]) for m in pilot if group_of(m) == g]
        count[g] = len(costs)
        means[g] = sum(costs) / len(costs) if costs else ACK_COST[g]
    total = {g: len(manifest["cases"]) * runs for g in AB_ARMS}
    total["planner"] = len(manifest["c_tasks"]) * len(C_VERSIONS) * runs
    remaining = {g: max(total[g] - count[g], 0) for g in total}
    spent = spent_usd(metas)
    projection = spent + sum(means[g] * remaining[g] for g in total)
    summary = {
        "cap_usd": ctx["cap_usd"],
        "spent_usd": round(spent, 6),
        "pilot_runs": count,
        "mean_cost_usd": {g: round(v, 6) for g, v in means.items()},
        "remaining_runs": remaining,
        "projection_usd": round(projection, 4),
    }
    (out / "pilot.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    not_run = sorted(m["run_id"] for m in pilot if m["status"] == "not run")
    missing = sorted(ids - {m["run_id"] for m in pilot})
    if not_run or missing:
        raise Stop(
            f"pilot run not run after its retry: {', '.join(not_run + missing)}",
            summary,
        )
    if projection > ctx["cap_usd"]:
        raise Stop(
            f"projection {projection:.2f} USD (spent + mean x remaining runs) exceeds the cap "
            f"{ctx['cap_usd']:.2f} USD",
            summary,
        )
    return summary


def write_stopped(ctx, stop):
    metas = load_metas(ctx["out"])
    lines = [
        stop.reason,
        "",
        f"- spent_usd: {spent_usd(metas):.4f}",
        f"- cap_usd: {ctx['cap_usd']:.2f}",
        f"- finished runs: {len(metas)}",
    ]
    for k, v in stop.details.items():
        lines.append(f"- {k}: {json.dumps(v)}")
    by = {}
    for m in metas:
        by.setdefault(m["arm_or_version"], []).append(m["status"])
    for arm, sts in sorted(by.items()):
        lines.append(
            f"- {arm}: {len(sts)} runs, {sts.count('not run')} not run, "
            f"{sts.count('contaminated')} contaminated"
        )
    lines += ["", "Ask the user. Do not raise --cap-usd without their explicit OK."]
    (ctx["out"] / "STOPPED.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- main


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["pilot", "full"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--cost-source", choices=["result", "stream"], default=None)
    ap.add_argument("--claude", default="~/.local/bin/claude")
    ap.add_argument("--cap-usd", type=float, default=300.0)
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args(argv)  # argparse exits 2 on bad arguments
    out = Path(args.out).expanduser()
    if args.cost_source is None:
        print(
            "refusing: --cost-source {result|stream} is required (T1 F-2)",
            file=sys.stderr,
        )
        return 2
    if not (out / "manifest.json").is_file():
        print(
            f"refusing: {out}/manifest.json not found (run prepare.py first)",
            file=sys.stderr,
        )
        return 2
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    claude = str(Path(args.claude).expanduser())
    try:
        version = (
            subprocess.run(
                [claude, "--version"], capture_output=True, text=True, timeout=60
            )
            .stdout.strip()
            .splitlines()[0]
        )
    except (OSError, subprocess.SubprocessError, IndexError):
        version = "unknown"
    (out / "run.json").write_text(
        json.dumps(
            {
                "cap_usd": args.cap_usd,
                "cost_source": args.cost_source,
                "claude_version": version,
                "runs": args.runs,
                "run_prefix": run_prefix(manifest),
                "set": manifest.get("set", "v1"),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    try:
        repo_paths = list(
            json.loads((HERE / "corpus.json").read_text())["repos"].values()
        )
    except (OSError, ValueError, KeyError):
        repo_paths = []
    ctx = {
        "out": out,
        "claude": claude,
        "cost_source": args.cost_source,
        "cap_usd": args.cap_usd,
        "repo_paths": repo_paths,
        "roots": contamination_roots(out),
        "known_ids": known_run_ids(manifest, args.runs, run_prefix(manifest)),
    }
    for stale in ("STOPPED.md", "DONE"):
        (out / stale).unlink(missing_ok=True)
    try:
        if args.mode == "pilot":
            batches = pilot_batches(manifest)
            run_batches(ctx, batches)
            summary = pilot_summary(ctx, batches, manifest, args.runs)
            log(
                f"pilot ok: projection {summary['projection_usd']} USD, cap {args.cap_usd}"
            )
        else:
            run_batches(ctx, full_batches(manifest, args.runs))
            (out / "DONE").write_text(utc_now() + "\n", encoding="utf-8")
            log("DONE")
    except ValueError as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2
    except Stop as stop:
        write_stopped(ctx, stop)
        print(f"STOPPED: {stop.reason}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
