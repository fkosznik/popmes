#!/usr/bin/env bash
# Fail if tracked files look like private keys or cloud credentials.
# The CI test password in the workflow is a fixture, not a production secret.
set -euo pipefail
cd "$(dirname "$0")/.."
if git grep -n -I -E 'BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY' -- . ':!.github/workflows/ci.yml' >/dev/null; then
  echo "A private key is tracked in git." >&2
  git grep -n -I -E 'BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY' -- . ':!.github/workflows/ci.yml' >&2 || true
  exit 1
fi
if git grep -n -I -E 'AKIA[0-9A-Z]{16}' -- . >/dev/null; then
  echo "An AWS access key id is tracked in git." >&2
  exit 1
fi
if git ls-files -z | python3 -c '
import sys
allowed_env = {".env.example"}
bad = []
raw = sys.stdin.buffer.read().split(b"\0")
suffixes = (".dump", ".backup", ".key", ".p12", ".pfx", ".pem", ".sqlite3")
markers = ("/secrets/", "/dumps/", "/backups/", "/private/")
for item in raw:
    if not item:
        continue
    path = item.decode()
    name = path.rsplit("/", 1)[-1]
    if name == ".env" or (name.startswith(".env.") and name not in allowed_env):
        bad.append(path)
        continue
    if path.endswith(suffixes) or any(mark in f"/{path}" for mark in markers):
        bad.append(path)
if bad:
    sys.stderr.write("Tracked files look like secrets, dumps, or local data:\n")
    sys.stderr.write("\n".join(bad) + "\n")
    sys.exit(1)
'; then
  :
else
  exit 1
fi
python3 - <<'PY'
import re
import sys
from pathlib import Path

path = Path(".env.example")
if not path.exists():
    sys.exit(0)
allowed_hosts = {"example.com", "example.invalid", "localhost", "127.0.0.1"}
bad_lines = []
for number, line in enumerate(path.read_text().splitlines(), 1):
    for match in re.findall(r"https?://[^\s#]+", line):
        host = match.split("/")[2].split("@")[-1].split(":")[0].lower().rstrip(".")
        if host in allowed_hosts or host.endswith(".example.com") or host.endswith(".example.invalid") or host.endswith(".example"):
            continue
        bad_lines.append(str(number))
if bad_lines:
    sys.stderr.write(
        ".env.example has a URL outside example.com, example.invalid, or localhost on lines: "
        + ", ".join(bad_lines)
        + "\n"
    )
    sys.exit(1)
PY
echo "No private keys, cloud key ids, dumps, or real example hosts in tracked files."
