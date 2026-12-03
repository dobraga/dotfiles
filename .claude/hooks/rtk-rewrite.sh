#!/usr/bin/env bash
# rtk-hook-version: 4
# RTK hook (Claude Code & Antigravity) — rewrites commands to use rtk for token savings.
# Requires: rtk >= 0.25.0, jq
#
# This is a thin delegating hook: all rewrite logic lives in `rtk rewrite`,
# which is the single source of truth (src/discover/registry.rs).
# To add or change rewrite rules, edit the Rust registry — not this file.

IS_AGY=0
if [ "${1:-}" = "--agy" ]; then
  IS_AGY=1
fi

INPUT=$(cat)

passthrough() {
  if [ "$IS_AGY" -eq 1 ]; then
    printf '{"decision":"allow"}\n'
  fi
  exit 0
}

if [ "$IS_AGY" -eq 0 ] && command -v jq &>/dev/null; then
  if jq -e 'has("toolCall") or has("conversationId") or has("hookEventName")' <<<"$INPUT" >/dev/null 2>&1; then
    IS_AGY=1
  fi
fi

if ! command -v jq &>/dev/null; then
  echo "[rtk] WARNING: jq is not installed. Hook cannot rewrite commands. Install jq: https://jqlang.github.io/jq/download/" >&2
  passthrough
fi

if ! command -v rtk &>/dev/null; then
  echo "[rtk] WARNING: rtk is not installed or not in PATH. Hook cannot rewrite commands. Install: https://github.com/rtk-ai/rtk#installation" >&2
  passthrough
fi

# Version guard: rtk rewrite exit-code protocol needs 0.25.0.
# Older binaries: warn once and exit cleanly (no silent failure).
RTK_VERSION=$(rtk --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)
if [ -n "$RTK_VERSION" ]; then
  MAJOR=$(echo "$RTK_VERSION" | cut -d. -f1)
  MINOR=$(echo "$RTK_VERSION" | cut -d. -f2)
  # Require >= 0.25.0
  if [ "$MAJOR" -eq 0 ] && [ "$MINOR" -lt 25 ]; then
    echo "[rtk] WARNING: rtk $RTK_VERSION is too old (need >= 0.25.0). Upgrade: cargo install rtk" >&2
    passthrough
  fi
fi

if [ "$IS_AGY" -eq 1 ]; then
  CMD=$(jq -r '.toolCall.args.CommandLine // empty' <<<"$INPUT" 2>/dev/null)
else
  CMD=$(jq -r '.tool_input.command // empty' <<<"$INPUT" 2>/dev/null)
fi

if [ -z "$CMD" ]; then
  passthrough
fi

# Delegate all rewrite logic to the Rust binary (rtk >= 0.25 exit protocol):
#   0 + stdout  rewrite, an allow rule covers it  -> rewrite and auto-allow
#   3 + stdout  rewrite, ask rule or no rule      -> rewrite, let the host prompt
#   1 / 2 / other  no rewrite or deny             -> pass through unchanged
# Scrub RTK_REWRITE_HOST: it relaxes rtk's approval gate and this hook turns
# exit 0 into an explicit allow.
REWRITTEN=$(env -u RTK_REWRITE_HOST rtk rewrite -- "$CMD" 2>/dev/null)
EXIT_CODE=$?
case $EXIT_CODE in
  0 | 3) ;;
  *) passthrough ;;
esac

# No change — nothing to do.
if [ "$CMD" = "$REWRITTEN" ]; then
  passthrough
fi

if [ "$IS_AGY" -eq 1 ]; then
  jq -nc \
    --arg cmd "$REWRITTEN" \
    '{
      "decision": "allow",
      "reason": "RTK auto-rewrite",
      "overwrite": {
        "CommandLine": $cmd
      }
    }'
  exit 0
fi

ORIGINAL_INPUT=$(jq -c '.tool_input' <<<"$INPUT")
UPDATED_INPUT=$(jq --arg cmd "$REWRITTEN" '.command = $cmd' <<<"$ORIGINAL_INPUT")

if [ "$EXIT_CODE" -eq 3 ]; then
  # Ask: rewrite but omit permissionDecision so Claude Code prompts the user.
  jq -n \
    --argjson updated "$UPDATED_INPUT" \
    '{
      "hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "updatedInput": $updated
      }
    }'
  exit 0
fi

jq -n \
  --argjson updated "$UPDATED_INPUT" \
  '{
    "hookSpecificOutput": {
      "hookEventName": "PreToolUse",
      "permissionDecision": "allow",
      "permissionDecisionReason": "RTK auto-rewrite",
      "updatedInput": $updated
    }
  }'
