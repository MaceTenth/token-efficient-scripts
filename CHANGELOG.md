# Changelog

All notable changes to the `token-efficient-scripts` plugin. Earlier history is in the git log.

## 0.8.0 — 2026-12-28

### Added
- **Shell fix** (`SessionStart`, on by default, option `shell_fix`): unmatched globs pass through in
  zsh as they do in bash, and `timeout` exists on macOS.
- **`/token-audit`** and `scripts/token-audit.py`: local, read-only report on cost shape, tool output,
  shell failures, compactions, and startup items that are never used.
- **Focused compaction summary** (`PreCompact`, opt-in, option `focused_summary`).
- `scripts/test-session-hooks.py`: 41 tests. `bench-recovery.py` gains ladder E (one call).
- Cheat-sheet row for unquoted globs in zsh, with a test.

### Changed
- `SKILL.md` leads with **round trips before tokens**, and the recovery ladder merges `--help` and the
  tight man grep into one call. The `man` hook's denial says the same.
- `SKILL.md` no longer sends agents to Grep/Glob first; the tested sessions did not offer them.
- The self-improvement protocol and validation summary moved to `references/maintenance.md`.
  `SKILL.md` is about 24% smaller (3,821 to 2,906 tokens, chars/4).

### Removed
- The `Stop` hook and `on-stop.sh`: it re-measured the same synthetic file after every reply.

### Measured
- 30 days of one user's transcripts (about 61,000 calls): context re-reads were about 62% of estimated
  cost; 529 zsh glob failures and 58 missing-`timeout` failures.
- Recovery, chars/4 proxy: 9 calls / 378 tokens to 5 calls / 546 tokens, 6/8 solved both ways.
- Summaries, five real sessions, 60 questions: focused 2,202 tokens at 73% recall; default format
  regenerated on the same input 3,419 tokens at 77%. The difference is within noise.

### Explicitly not claimed
- **No measured cost saving.** 60 A/B runs on five short tasks: v0.7.0 cut tool output about 27% but
  cost was unchanged. v0.8.0 as a whole has not been A/B tested, and long sessions were not tested.
- **No summary format won.** Prose, Markdown, YAML and triples were all within noise of each other.
- Always-loaded rules were tested and **not shipped**: less output, slightly more calls, same cost.

## 0.7.0 — 2026-10-19

### Added — commands run only to check something

Earlier releases covered commands that ask a question of data, and recovering from a failed
command. This one covers the commands an agent runs only to learn a verdict: a test suite, a
build, git history, an archive extraction. They print a running log by default; the agent needs
*did it pass*, *what broke*, or *which files*.

- **`SKILL.md` section** with the quiet forms: `pytest -q` (plus an `&& echo ok || tail -5 log`
  wrapper and `--disable-warnings`), `grep -m5 'error:'` for compilers,
  `cargo build -q --message-format=short`, `git log --oneline`, `git show/diff --name-only`,
  `tar -xf`, `unzip -q`.
- **New correctness guardrail:** a fixed `head`/`tail` cut can drop the answer from diagnostic
  output. Cut by content, not by line count.
- **Trigger description extended** so the skill loads when running tests, builds, git or archive
  extraction for a verdict. Without it the new section would never fire.
- **`scripts/bench-verify.py`**, **`/bench-verify`** and **`run-bench-verify.sh`**: ten
  scenarios on generated, repeatable fixtures (pytest, clang++, cargo, git, unzip, tar). Each
  compares the loud habit with the quiet form on tokens, whether the answer survived, and median
  wall clock. A missing tool is reported not-applicable. Exits 1 if a quiet form loses the answer.
- **`references/verification-output.md`**: method, results, traps, limitations, append-only log.

### Measured

Darwin 25.5 arm64, cl100k_base, two runs on the same host:

- **31,031 → 893 tokens (97.1% fewer)** across the ten scenarios; the second run gave
  30,963 → 893 (97.1%). Every quiet form kept the answer in both runs.
- Per scenario: 69.9% (cargo) to 100.0% (`unzip -q`, `tar -xf`).
- The pytest baseline is plain `pytest`. `pytest -v` printed 5,254 tokens for the passing
  suite, 11× plain `pytest`; no headline number uses it.
- The trap: on a 400-line C++ template error, `| head -20` kept one of two root causes and
  `| tail -20` kept neither. `grep -m5 'error:'` kept both in 219 tokens.

### Explicitly not claimed

- **No speed saving.** 1.30s → 1.26s in total, within noise. The tools do the same work either
  way.
- **The quiet forms answer a narrower question.** `--name-only` says which files changed, not
  what changed; `--disable-warnings` hides warnings. Use them only when they answer the question
  asked.
- **Adherence is unmeasured, and nothing enforces this.** There is deliberately no hook:
  `pytest -v` and a full `git diff` are sometimes the right call.
- **One host, synthetic fixtures.** The compiler scenario is clang/libc++-specific.

## 0.6.0 — 2026-08-31

### Added — enforcement

v0.5.0 measured the cheap path and documented it in the skill. A skill cannot enforce anything:
it is injected text competing with a very strong training prior. This release adds the part the
harness executes.

- **`PreToolUse(Bash)` hook** (`scripts/pre-bash-man.py`) that **denies** an unfiltered `man`
  and returns the escalation ladder as `permissionDecisionReason`, so the guidance reaches the
  model rather than a debug log. (Note: `stderr` from a hook does *not* reach the model, so the
  `exit 2` pattern would block silently and teach nothing.)
- Deliberately narrow, verified against 18 cases. Denies `man find`, `man 5 hosts`,
  `MANWIDTH=80 man date`, and pipes that don't reduce (`| col -b`, `| less`, `| cat`). Allows a
  reducing filter, `-k`/`-w`/`-f`/`--help`, file redirects, and `TE_ALLOW_MAN=1`. No false
  positives on `human`, `command -v man`, `/usr/share/man`, bare `man`.
- **Fails open** on malformed stdin, missing fields, or a non-Bash tool — a hook that misfires
  is worse than no hook. Stdlib only, no `jq`.
- Disable by removing the `PreToolUse` block from `hooks/hooks.json`.

### Measured

The denial costs **229 tokens** vs the **3,290-token** average man page it replaces (93% less),
and unlike a plain refusal it is actionable.

### Fixed

- Platform table: `find … -exec basename {} ';'` now includes **`-mindepth 1`**. Without it
  `basename` also emits the starting directory (78 entries vs 77 for `/etc`). Found by a fresh
  headless agent during end-to-end hook testing, which independently produced the better form.

### Verified end-to-end

The hook was tested in a fresh `claude -p` process via `--settings`, not just unit-tested:

- `man find` → **denied**, and the ladder reached the model, which correctly reported it was
  "blocked by a hook … advising cheaper alternatives".
- `man find | col -b | grep -nE -m3 -B2 -A3 'maxdepth'` → **allowed**, ran, 7 lines. The hook
  does not block Bash generally.
- Given a real failure (`find -printf`), an agent reached the correct BSD form in 3 commands and
  **never attempted `man find`** — 0 hook denials. A single trial, and the honest reading is that
  the hook is *insurance* for a habit this model did not exhibit here, not a routine intervention.
  It does not establish how often the habit occurs.

### Explicitly not claimed

- **This enforces one habit, not the skill.** Everything else in `SKILL.md` remains a
  suggestion the model can ignore.
- **Adherence is still unmeasured.** The benchmarks measure what each recovery path *costs*, not
  how often a model *chooses* it. A real-world savings claim needs an adherence experiment
  (same failing command, N trials, with and without the skill) that has not been run.

## 0.5.0 — 2026-08-31

### Added — failed-command recovery

The skill covered writing a good command; it said nothing about the moment a command **fails**,
where the default reflex (read the man page) is the most expensive documentation habit available.

- **New skill section: "When a command fails — recover in this order."** A cheapest-first
  escalation ladder: the error text you already have → `cmd --help` → a tight `man | grep` →
  the web, and only for what local docs structurally cannot say.
- **New platform table** in the cheat sheet: the eight measured GNU→BSD/macOS fixes
  (`date -v`, `stat -f %z`, `du -d`, `grep -E`, `xargs -0`, `sed -i ''`, `-exec basename`,
  `gtimeout`), so an agent with the skill loaded pays **zero** tokens for these.
- **New benchmark** `scripts/bench-recovery.py` + `scripts/run-bench-recovery.sh`, measuring
  every recovery strategy on three axes: tokens returned, whether that text **actually contains
  the answer**, and wall clock. Every replacement command is verified correct in the same run.
  Scenarios are **prechecked** — on GNU userland the benchmark reports *not applicable* instead
  of producing meaningless numbers. `BENCH_NET=0` skips the network leg.
- **New command** `/token-efficient-scripts:bench-recovery`.
- **New reference** `references/cli-failure-recovery.md` — method, per-scenario table, traps,
  limitations.
- **Two new correctness guardrails:** a man page you got may not be the tool you meant
  (`man timeout` returns ncurses `curs_inopts(3X)`); GNU flags are not BSD flags.
- Skill `description` now also triggers on a **just-failed** command, not only on writing one.

### Measured (Darwin 25.5 arm64, cl100k_base, all fixes verified correct)

| | tokens | solved | tool calls | wall clock |
|---|---:|:---:|:---:|---:|
| straight to `man` | 26,316 | 6/8 | 8 | 0.85s |
| error → `--help` → tight `man\|grep` → web | **3,166** | **8/8** | 11 | 0.90s |

**8.3× fewer tokens, two more scenarios solved.** The man-page leg alone drops 30×
(26,316 → 870) for the same 6/8 answers.

### Explicitly not claimed

- **No speed saving.** Every ladder measured within 0.43–0.90s; the benchmark does not
  demonstrate a wall-clock win and the docs say so.
- **Costs round trips.** Per failure the naive path is 1 tool call; the ladder is 0–3.
- **Platform-specific.** These are BSD-userland failures; on GNU userland they do not occur.
- Single host, `cl100k_base` proxy. Token counts are directional; the ordering of strategies
  is the robust finding.

## 0.4.0 and earlier

Three-tier skill (output control, predicate pushdown, code trimming), correctness guardrails,
`/bench` benchmark with an append-only findings log, stop hook, and a weekly unattended
re-benchmark. See the git log and `references/benchmark-findings.md`.
