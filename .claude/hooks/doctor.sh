#!/usr/bin/env bash
# Claude startup health check (SessionStart hook). Silent when healthy; prints
# warnings (added to session context) when something is off. Never blocks: exit 0.
# Currently checks claude-mem: worker up, versions aligned, no write errors,
# observations keeping up with prompts. Tries to restart a dead worker once.
set -u

MEM_DIR="${CLAUDE_MEM_DATA_DIR:-$HOME/.claude-mem}"
PLUGINS="$HOME/.claude/plugins/installed_plugins.json"
PORT="${CLAUDE_MEM_WORKER_PORT:-37777}"
warn=()

installed=$(python3 -I - "$PLUGINS" <<'EOF' 2>/dev/null
import json, sys
d = json.load(open(sys.argv[1]))["plugins"].get("claude-mem@thedotmack", [])
user = next((e for e in d if e["scope"] == "user"), None)
import os
stale = sorted({e["version"] for e in d if e["scope"] == "project" and os.path.isdir(e.get("projectPath", ""))} - {user["version"] if user else ""})
print((user or {}).get("version", ""), (user or {}).get("installPath", ""), ",".join(stale))
EOF
)
read -r want_ver want_path stale <<<"$installed"

health() { curl -s -m 3 "http://127.0.0.1:$PORT/api/health" 2>/dev/null; }
h=$(health)

# 1. worker up (try one restart)
if [ -z "$h" ] && [ -n "$want_path" ] && command -v bun >/dev/null; then
  timeout 40 bun "$want_path/scripts/worker-service.cjs" start >/dev/null 2>&1
  h=$(health)
  [ -n "$h" ] && warn+=("claude-mem worker was down; restarted it.")
fi
if [ -z "$h" ]; then
  warn+=("claude-mem worker is not responding on :$PORT (run: bun $want_path/scripts/worker-service.cjs start).")
else
  # 2. running worker version == installed user version
  run_ver=$(python3 -I -c 'import json,sys;print(json.loads(sys.argv[1]).get("version",""))' "$h" 2>/dev/null)
  [ -n "$want_ver" ] && [ "$run_ver" != "$want_ver" ] &&
    warn+=("claude-mem worker is $run_ver but installed is $want_ver (restart the worker).")
fi
[ -n "${stale:-}" ] &&
  warn+=("claude-mem project-scope entries still on ${stale} (user scope is $want_ver); run: claude plugin update claude-mem@thedotmack --scope project.")

# 2b. hook launcher must be the plugin's, not the old shell wrapper
cm=$(command -v claude-mem 2>/dev/null)
if [ -z "$cm" ]; then
  warn+=("claude-mem launcher not found in PATH: memory hooks are inactive (run: npx claude-mem install).")
elif [ "$(head -c2 "$cm" 2>/dev/null)" = '#!' ] && grep -q 'worker-service.cjs' "$cm" 2>/dev/null; then
  warn+=("$cm is the old shell wrapper, not the claude-mem hook launcher: memory hooks are inactive (move it aside, then run: npx claude-mem install, and restart Claude).")
fi

# 3. storage errors since the worker started (older log lines are ignored)
log=$(find "$MEM_DIR/logs" -name 'claude-mem-*.log' -printf '%T@ %p\n' 2>/dev/null | sort -rn | head -1 | cut -d' ' -f2-)
if [ -n "$log" ] && [ -n "$h" ]; then
  up=$(python3 -I -c 'import json,sys;print(int(json.loads(sys.argv[1]).get("uptime",0)))' "$h" 2>/dev/null || echo 0)
  since=$(date -d "@$(( $(date +%s) - ${up:-0} ))" '+%Y-%m-%d %H:%M:%S')
  n=$(tail -n 2000 "$log" | awk -v s="$since" 'substr($0,2,19) >= s' | grep -cE 'Failed to persist|Observation storage failed|has no column|code=model_unavailable')
  [ "${n:-0}" -gt 0 ] && warn+=("claude-mem: $n storage/observer errors since worker start (see $log).")
fi

# 4. observations keeping up with prompts (read-only DB check)
lag=$(python3 -I - "$MEM_DIR/claude-mem.db" <<'EOF' 2>/dev/null
import sqlite3, sys, time
c = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True, timeout=3)
p = c.execute("select max(created_at_epoch) from user_prompts").fetchone()[0] or 0
o = c.execute("select max(created_at_epoch) from observations").fetchone()[0] or 0
h = (p - o) / 3.6e6
print(f"{h:.0f}" if h > 12 and time.time() * 1000 - p < 36e5 * 48 else "")
EOF
)
[ -n "$lag" ] && warn+=("claude-mem: latest observation is ${lag}h older than the latest prompt; capture may be stalled.")

if [ "${#warn[@]}" -gt 0 ]; then
  # systemMessage is shown to the user; plain stdout would only reach the model
  python3 -I -c 'import json,sys;print(json.dumps({"systemMessage":"doctor.sh:\n- "+"\n- ".join(sys.argv[1:])}))' "${warn[@]}"
fi
exit 0
