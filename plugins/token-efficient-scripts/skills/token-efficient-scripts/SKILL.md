---
name: token-efficient-scripts
description: Write throwaway bash/python commands used by Codex-, Claude-, or similar agent harnesses for one-off searching, counting, filtering, or aggregation over files, logs, simple CSV, or JSON. Use when a disposable command should answer a question while returning minimal tool output and avoiding unnecessary work. Prioritize correctness, output control, predicate pushdown, and only then code trimming. Also use the moment a shell command has just FAILED with an unknown/illegal flag or a missing binary, to recover the correct invocation cheaply instead of dumping a whole man page into context. Also use when running a test suite, a build or compile, git log/show/diff, or an archive extraction only to learn the verdict (pass/fail, what broke, which files), to ask for the tool's quiet form instead of its full log. Do NOT use for production, library, or long-lived code where robustness and readability matter.
---

# Token-efficient throwaway scripts

For agent-written one-off scripts, context use is often dominated by **output tokens** (what the command returns to the harness), not the code. Optimize in this order. A 10-task validation found the same answer in every experiment, with a 90.4% mean output reduction across seven output-focused tasks. See [references/benchmark-findings.md](references/benchmark-findings.md) when evaluating the evidence or quoting results.

## Count round trips before tokens

Every extra tool call re-reads the whole conversation. In 30 days of one user's sessions the median call carried 287K tokens of context, so one extra call cost about as much as ~3,000 tokens of output. In a short session it costs far less.

- **Put independent lookups in one turn:** parallel tool calls, or one Bash call that runs several commands.
- **Never spend a second call to trim a small output.** Get the answer in one call, even if it prints a little more.
- **Do not re-read a file whose content is already in context.**
- Use the harness's own search/read tools when they exist and fit; many Claude Code sessions no longer offer Grep or Glob, so shell `grep`/`rg`/`find` is fine there. Use Python only when a one-liner cannot do it cleanly.

## Tier 1 — Control output (40.6–99.999% measured; the dominant lever)

Treat every printed token as context cost. Harnesses may truncate, compact, or cache tool output differently, but unbounded output can still dwarf a short command.

- **Return the answer, not the data.** Use `grep -c`/`rg -c` for matching-line counts; use `wc -l`, `uniq -c`, or `awk` sums/counts to aggregate instead of dumping rows.
- **Cap exploratory output:** `| head -N`, SQL `LIMIT`, `jq '.[:N]'`. Never let a listing run unbounded.
- **Project only needed fields**, not whole records: `jq -r '.[].id'` not `jq '.'`; `awk '{print $1}'` not the whole line. (~83% on record dumps.)
- **Prefer compact/tabular output when machine readability is enough:** use `jq -c` or `jq -r '…|@tsv'` instead of `jq '.'`. Complete compact JSON saved 40.64% in the validation; savings depend on structure.
- **Need the full data? Spill to a file, print a summary + path** — don't stream it through context:
  `cmd > /tmp/out.txt; echo "$(wc -l </tmp/out.txt) rows -> /tmp/out.txt"; head -3 /tmp/out.txt` (137k tokens → 84.)

## Tier 2 — Push predicates early & benchmark fast tools (1.68× measured for filter-before-sort)

- **Filter closest to the source.** `awk '$4==500{print $1}' log | sort -u` beats `sort log | awk …` — the filter shrinks what later stages process. This also fixes slow sort-heavy pipelines.
- **Filter inside the reader, not after:** `jq 'select(...)'` beats `jq '.[]' | grep`. (1.5×.)
- **Prefer `rg`/`fd` when installed**, but treat speed as workload-dependent; fall back to `grep`/`find` if absent. In the validation workload, `rg -c` was 6.99× faster than `grep -c`, not a universal ratio.
- **Short-circuit large sources:** `find … | head` stops early. Worth it only when the source is large or each item is expensive; negligible on small trees.
- Drop useless `cat` and redundant pipe stages.

## Tier 3 — Trim the code after correctness (40% fewer command tokens in one test)

- **Default to bash over Python** for the aggregation/transform work that has no native tool — `awk`, `jq`, `sort`, `uniq`, `wc`, counts, sums, group-by. Fall back to Python only when a one-liner can't do it cleanly: complex/quoted-CSV parsing, multi-key grouping, or cross-platform logic.
- **For throwaway Python, skip the ceremony — readability is not a goal for one-off code.** No comments, no docstrings, no `argparse` (use `sys.argv`), no `main()`/`if __name__`, no try/except (a traceback is acceptable for a disposable script). Add any of these back only if the script will live on or if error handling actually protects correctness or prevents a flood of failure output.
- **Remove unnecessary intermediate variables**; keep variables that clarify semantics or prevent repeated work.
- **1-token names, not 1-char golf.** `count` and `c` both cost 1 token; keep normal spacing. Golfing saves characters, not tokens, and hurts correctness review.
- **Do not infer speed from brevity.** The validation's shorter `awk` command used 40% fewer command tokens but ran 3.29× slower than its Python baseline.

## Commands run only to check something — ask for the verdict, not the log (97.1% fewer tokens measured)

Tests, builds, git inspection and archive extraction print a running log; you need *did it pass*, *what broke*, or *which files*. Most tools have a quiet form that returns just that. Use it when it answers the question you are asking.

- **Tests:** `pytest -q`, not `-v` (`-v` was 11× plain `pytest`). Only need pass/fail? `pytest -q >/tmp/t.log 2>&1 && echo ok || tail -5 /tmp/t.log`. Test runners print their summary **last**. Warnings can be most of the output: add `--disable-warnings` when they are not the question.
- **Compilers:** the root cause comes **first**, and template notes bury the next one. Use `2>&1 | grep -m5 'error:'`, not `| head` or `| tail`. Rust: `cargo build -q --message-format=short`.
- **git:** `git log --oneline -N`. Which files changed: `git show --name-only --format= <rev>`, `git diff --name-only A B` (`--stat` adds line counts). Only when the question is *which* files, not *what* changed.
- **Archives:** drop the `v`: `tar -xf`, `unzip -q`. Success is the exit status; if the harness does not show it, append `; echo rc=$?`.
- This saves tokens, **not time**: measured runtimes were unchanged. See [references/verification-output.md](references/verification-output.md).

## When a command fails — recover in this order (8.3× fewer tokens than reading the man page)

A failed command is a fork in the road, and the default reflex — read the man page — is the
worst option measured: ~3,290 tokens per lookup, and it still cannot answer when the flag does
not exist on this platform. Escalate cheapest-first and **stop at the first hit**.

1. **Re-read the error you already have. It costs nothing.** BSD/macOS tools reject a bad flag
   with their synopsis attached, which solved **3/8** measured failures with zero tool calls.
   Never spend a call before reading what the failure already told you.
2. **Ask `--help` and the man page together, in ONE call:**
   `cmd --help 2>&1 | head -20; man cmd | col -b | grep -nE -m3 -B2 -A3 '<semantic phrase>'`
   As two separate steps this took 9 calls for eight failures; merged it takes 5, with the same 6/8 solved.
   - Probe the **concept**, not the flag you guessed: `depth`, `size of file`, `in-place`, `null`.
   - **`-B2` matters**: flag names sit *above* their prose.
   - **`-m3`, not `| head -N`** on the man page: a `head` cap gets eaten by early false positives.
   - **The grep returned nothing? That is the answer**: the flag does not exist here. Go to 3.
3. **Search the web** (~800 tokens for one `WebSearch`), but only for what local docs structurally
   cannot say: *"this flag/tool does not exist on this platform, use X instead."*

**Never run `man cmd` unpiped.** The tight grep returned the same 6/8 answers for 1/30th of the
tokens (870 vs 26,316). This saves tokens, not time. See
[references/cli-failure-recovery.md](references/cli-failure-recovery.md).

## Correctness guardrails (a smaller script must give the SAME answer)

- **`wc -l` counts newlines, not lines** — off by one per file lacking a trailing newline.
- **`cat file1 file2` glues the last token of one file to the first of the next** when files lack a trailing newline. Process files separately (`awk` over the file list, `grep -h`) when boundaries matter.
- **`sort` before `uniq`** — `uniq` only dedupes adjacent lines.
- **Ties make "top N" ambiguous** — a different tie-break order is not a bug.
- **Judge equivalence on the data, not the formatting** (dict vs columnar, quoting, trailing spaces).
- **A fixed `head`/`tail` cut can drop the answer from diagnostic output.** On a C++ template error, `| head -20` kept one of two root causes and `| tail -20` kept neither; `grep -m5 'error:'` kept both. Cut by content, not by line count.
- **A man page you got may not be the tool you meant.** `man timeout` on macOS returns ncurses `curs_inopts(3X)` — Xcode's SDK ships a `timeout(3x)` C-function page, and `man` resolves the name to it even though no `timeout(1)` command exists. The page is correct and irrelevant. Check its header names your command before trusting it.
- **GNU flags are not BSD flags.** `date -d`, `stat -c`, `du --max-depth`, `grep -P`, `xargs -d`, `sed -i` (bare), `find -printf` and `timeout` all fail on macOS. Use the platform table in the cheat sheet.

Evidence, method and limits: [references/benchmark-findings.md](references/benchmark-findings.md). The percentages here are reductions in **command output**, not in total session cost.

## Cheat sheet

| Task | Instead of Python | Use |
|---|---|---|
| Count matching lines | print matches | `grep -c` / `rg -c` |
| Count files recursively | `os.walk` | `find root -type f \| wc -l` |
| Sum/avg a simple unquoted CSV column | `csv` module | `awk -F, '{s+=$2}END{print s}'` |
| Group-by aggregate | `defaultdict` | `awk '{s[$k]+=$v}END{...}'` |
| Filter JSON array | `json.load`+loop | `jq '.[] \| select(...)'` |
| Top-N frequency | `Counter` (small) | `sort\|uniq -c\|sort -rn\|head` |
| Files by mtime/size | `os.walk`+stat | `find -mtime/-size` |

### When a GNU invocation fails on BSD/macOS

Use these directly instead of paying for a lookup. Every replacement is verified to run
correctly on macOS **except `gtimeout`**, which needs `brew install coreutils` and is untested
here — so the `perl` fallback leads that row.

| Failed with (GNU) | On BSD/macOS use |
|---|---|
| `grep --include=*.py`: zsh `no matches found` | quote the glob: `--include='*.py'` (the plugin's shell fix also handles it) |
| `date -d '2 days ago'` | `date -v-2d` |
| `stat -c %s f` | `stat -f %z f` |
| `du --max-depth=N` | `du -d N` |
| `grep -P '\d+'` | `grep -E '[0-9]+'` |
| `xargs -d,` | `tr ',' '\0' \| xargs -0` |
| `sed -i s/a/b/ f` | `sed -i '' s/a/b/ f` |
| `find … -printf '%f\n'` | `find … -mindepth 1 -exec basename {} ';'` (`-mindepth 1` drops the start dir, which `basename` would otherwise emit) |
| `timeout N cmd` | `perl -e 'alarm N; exec @ARGV' cmd` (verified; nothing to install; the plugin's shell fix also provides `timeout`), or `gtimeout` after `brew install coreutils` (untested here) |

Prior art: this generalizes Infracost's "predicate pushdown" (push filtering close to the data) to script authoring, adding the output-frugality and correctness dimensions.
