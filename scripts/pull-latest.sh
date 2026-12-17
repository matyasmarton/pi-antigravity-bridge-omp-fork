#!/usr/bin/env bash
# Pull the latest pushed port of pi-antigravity-bridge-omp-fork into
# ~/.omp/plugins. omp's own updaters (`omp update --plugins`,
# `omp plugin upgrade`) only handle marketplace plugins, and plain
# `bun update <pkg>` does not re-resolve git dependencies to a new
# commit. Removing the lockfile package entry + installed copy forces
# bun install to re-resolve the github: spec to current HEAD.
set -euo pipefail

PLUGINS_DIR="${OMP_PLUGINS_DIR:-$HOME/.omp/plugins}"
cd "$PLUGINS_DIR"

python3 - <<'PY'
import re
txt = open('bun.lock').read()
pat = re.compile(r'\n\s*"pi-antigravity-bridge-omp-fork": \["pi-antigravity-bridge-omp-fork@github:[^"]*", \{[^\n]*\}[^\n]*\],')
new, n = pat.subn('\n', txt)
assert n == 1, f"expected 1 lock entry removed, got {n}"
open('bun.lock', 'w').write(new)
PY

rm -rf node_modules/pi-antigravity-bridge-omp-fork
bun install
grep -o 'pi-antigravity-bridge-omp-fork@github[^"]*' bun.lock | head -1
