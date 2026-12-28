---
description: Audit where this machine's Claude Code tokens really go, including unused plugins, skills and connectors loaded at startup.
---

# /token-audit — where the tokens go, and what to switch off

1. Run it (local and read-only; prints aggregates, never conversation text). `$ARGUMENTS` may hold `--days N`:
   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/token-audit.py" $ARGUMENTS
   ```
2. Report, in plain words: the cost shape, median context per call, the top shell failures, and what loads at startup without being used. Sizes are estimates; say so.
3. Recommend what to switch off, biggest unused first. "Unused" only means no recorded call in the window, so ask about anything that may be seasonal, new, or used only by typing its command.
4. **Change nothing until the user picks from the list.** A plugin cannot switch these off by itself. Then use the matching control:

   | Item | How to switch it off |
   |---|---|
   | Plugin (skills, hooks, servers) | `claude plugin disable <name>@<marketplace>`; undo with `enable` |
   | Personal or project skill | `"skillOverrides": {"<skill>": "off"}` in settings, or `"name-only"` to keep the name without the description |
   | claude.ai connector or MCP server | the `/mcp` toggle (saved per project), or the app's connector settings |
   | All claude.ai connectors | `"disableClaudeAiConnectors": true` in settings |

5. Changes show in a new session. Compare `/context` before and after instead of promising a number.
