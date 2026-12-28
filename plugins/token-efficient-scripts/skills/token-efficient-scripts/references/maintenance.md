# Maintaining this skill

Moved out of SKILL.md in v0.8.0 so it is not loaded on every use.

## Self-improvement protocol (run this when you benchmark or discover something new)

This skill is designed to learn from its own use. When a run produces a measurement or a failure mode not already recorded:

1. **Always append** the raw result to the findings log — an append-only log, cheap to grow. Standalone: `references/benchmark-findings.md` (helper: `python3 references/log-run.py "<title>" < body.md`). Installed as a plugin: the shipped file is a read-only cache, so runtime findings go to `${CLAUDE_PLUGIN_DATA}/findings-log.md` (the `/bench` command does this for you). Record the environment (machine, tools present, tokenizer used) and whether the optimized command gave the **same answer**.
2. **Only edit the tiers/guardrails in SKILL.md when a finding is (a) replicated across ≥2 runs and (b) material** — a new guardrail, a corrected range, or a technique that changes the priority order. Keep SKILL.md lean: every line here is re-loaded into context on each use, so unproven detail belongs in the reference log, not there.
3. **Never inflate a claim.** If a run contradicts a stated range (e.g. compact-JSON savings came in at ~50%, not 50–79%), correct the range there and cite the run. Prefer measured ranges + environment over universal percentages.
4. New correctness traps go straight into SKILL.md's guardrails list (they are cheap and high-value); new speed/token magnitudes stay as ranges.

## Validation summary

Ten deterministic throwaway tasks were tested on Darwin arm64. Every optimized command produced the same task answer as its baseline.

- Seven output-focused tasks averaged **90.4% fewer output tokens**; the median reduction was **99.97%**.
- Answer/preview/spill tasks, excluding a case that required the complete JSON value, produced a **99.16% combined reduction**.
- Compact JSON saved **40.64%**, below the earlier 50–79% estimate.
- Filter-before-sort ran **1.68× faster**; `rg -c` ran **6.99× faster** than `grep -c` on the tested workload.
- Spilling complete results to a file saved **99.97% of returned tokens** but ran **1.64× slower**.
- Shortening a Python command to `awk` cut command tokens **40%** but ran **3.29× slower**.

- Recovering from a **failed** command: the full-man-page reflex cost **4,386 tokens per answer** and solved only 6/8; an error -> `--help` -> tight-`man|grep` -> web ladder solved **8/8 for 3,166 tokens** (8.3x fewer). It saves tokens and answer rate, **not** wall clock. See [references/cli-failure-recovery.md](references/cli-failure-recovery.md).
- Commands run only for a verdict (tests, builds, git, archives): the quiet form returned **97.1% fewer tokens** across ten scenarios (31,031 → 893), kept every answer in two runs, and ran **no faster**. See [references/verification-output.md](references/verification-output.md).

Interpret token counts as directional: the benchmark used `cl100k_base` for continuity with the original measurements, not the private tokenizer or billing behavior of every current agent harness. Do not turn these measurements into a universal monthly cost claim without a representative workload, current pricing, and harness-specific accounting. Read [references/benchmark-findings.md](references/benchmark-findings.md) for the full experiment table, methodology, and limitations.

