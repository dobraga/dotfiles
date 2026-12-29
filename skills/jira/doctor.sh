#!/usr/bin/env bash
# Check that acli is installed and authenticated for Jira. Exit 0 = healthy.
if ! command -v acli > /dev/null; then
  echo "FAIL acli not found in PATH. Run: skills/jira/install.sh"
  exit 1
fi
# acli blocks forever while the OS keyring is locked. macOS may lack `timeout`.
limit="$(command -v timeout || command -v gtimeout)"
run() { ${limit:+"$limit" 20} acli "$@" < /dev/null 2>&1; }
locked() {
  echo "FAIL acli did not answer in 20s, probably a locked keyring. Unlock your login keyring and retry."
  exit 1
}

version="$(run --version)"
[ $? -eq 124 ] && locked
echo "ok   acli $(grep -m1 -i version <<< "$version")"

out="$(run jira auth status)"
status=$?
[ "$status" -eq 124 ] && locked
if [ "$status" -ne 0 ] || ! grep -q "Authenticated" <<< "$out"; then
  echo "FAIL not authenticated to Jira. Run: acli jira auth login"
  exit 1
fi
echo "ok   $(grep -m1 Site <<< "$out" | sed 's/^ *//')"
