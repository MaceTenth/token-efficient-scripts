#!/usr/bin/env bash
# PreCompact hook (OPT-IN: the `focused_summary` plugin option). Stdout becomes summary instructions.
[ "${CLAUDE_PLUGIN_OPTION_FOCUSED_SUMMARY:-false}" = "true" ] || exit 0
cat <<'X'
These instructions replace the default section list. Write the handoff that will REPLACE this conversation: a fresh agent must continue from it alone. If the user gave a focus for this compaction, follow it first.
Keep, most important first:
- the user's goal, and explicit constraints and preferences, in their words where wording matters;
- decisions made and WHY, including rejected options;
- exact identifiers: file paths, URLs, IDs, commands, numbers, names;
- verified facts and results; what was tried and failed;
- current state, permissions granted or refused, unfinished work, and the next step.
For content that is cheap to re-read, give its path instead of its text.
Leave out narration, general concepts and superseded states. Never write out secret values.
Use at most 10,000 characters. Choose whatever format (bullets, tables, key-value, prose) best preserves each part.
X
