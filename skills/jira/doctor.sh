#!/usr/bin/env bash
# Check that acli is installed and authenticated for Jira. Exit 0 = healthy.
if ! command -v acli > /dev/null; then
  echo "FAIL acli not found in PATH. Run: skills/jira/install.sh"
  exit 1
fi
echo "ok   acli $(acli --version 2>&1 | grep -m1 -i version)"

if ! out="$(acli jira auth status 2>&1)" || ! grep -q "Authenticated" <<< "$out"; then
  echo "FAIL not authenticated to Jira. Run: acli jira auth login"
  exit 1
fi
echo "ok   $(grep -m1 Site <<< "$out" | sed 's/^ *//')"
