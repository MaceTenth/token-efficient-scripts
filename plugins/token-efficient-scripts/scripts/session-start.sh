#!/usr/bin/env bash
# SessionStart hook: make the shell behave the way agents expect, once, so the first try works.
# Prints nothing (stdout would enter context). Fails open. Off switch: the `shell_fix` plugin option.
[ "${CLAUDE_PLUGIN_OPTION_SHELL_FIX:-true}" = "false" ] && exit 0
[ -n "${CLAUDE_ENV_FILE:-}" ] || exit 0
src="$(cd "$(dirname "$0")" && pwd)/shell-env.sh"
grep -qF 'token-efficient-scripts: sourced' "$CLAUDE_ENV_FILE" 2>/dev/null && exit 0   # resume/compact: already there
cat "$src" >> "$CLAUDE_ENV_FILE" 2>/dev/null
exit 0
