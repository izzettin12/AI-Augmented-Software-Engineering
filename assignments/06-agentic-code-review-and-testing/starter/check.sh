#!/usr/bin/env bash
# Local guardrail: the same three gates CI runs. Any failure exits non-zero.
set -euo pipefail
cd "$(dirname "$0")"
echo "== black (format check)";  black --check .
echo "== ruff (lint)";           ruff check .
echo "== pytest";                pytest
echo "All guardrails passed."
