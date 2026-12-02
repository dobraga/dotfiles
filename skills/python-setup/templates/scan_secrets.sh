#!/usr/bin/env bash
# Scan the lines a pull request adds for secrets. The pre-commit hook only sees staged changes,
# so it cannot guard CI. Outside a pull request there is no base branch and nothing to scan.
# Needs curl, git and sha256sum in the CI image. Update VERSION and SHA256 together
# (checksums.txt of the release: https://github.com/betterleaks/betterleaks/releases).
set -euo pipefail

VERSION="2.0.0-rc.16"
SHA256="13ee803f2e3ce33708937ac8e881979a1c4b935c8fec919c681ef380f429d3bd"
ARCHIVE="betterleaks_${VERSION}_linux_x64.tar.gz"

base="${BITBUCKET_PR_DESTINATION_BRANCH:-${GITHUB_BASE_REF:-}}"
if [ -z "$base" ]; then
    echo "Not a pull request: nothing to scan."
    exit 0
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

curl -fsSL -o "$tmp/$ARCHIVE" \
    "https://github.com/betterleaks/betterleaks/releases/download/v${VERSION}/${ARCHIVE}"
echo "${SHA256}  $tmp/$ARCHIVE" | sha256sum -c -
tar -xzf "$tmp/$ARCHIVE" -C "$tmp" betterleaks

git fetch --quiet origin "+refs/heads/${base}:refs/remotes/origin/${base}"
if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
    git fetch --quiet --unshallow origin
fi

git diff --no-ext-diff --no-textconv --no-color --src-prefix=a/ --dst-prefix=b/ \
    "origin/${base}...HEAD" | "$tmp/betterleaks" stdin --git-diff --redact
