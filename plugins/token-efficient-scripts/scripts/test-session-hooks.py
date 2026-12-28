#!/usr/bin/env python3
# Tests for the SessionStart shell fix, the opt-in PreCompact hook and token-audit.py.
# Stdlib only, free, no network, hermetic (own tmp dirs). Exits non-zero on any failure.
import json, os, shutil, subprocess as s, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); D = tempfile.mkdtemp(); fails = []; n = 0
def ck(name, got, want):
    global n; n += 1; good = got == want
    if not good: fails.append(name)
    print(f"  {'ok  ' if good else 'FAIL'} {name}" + ("" if good else f": got {got!r}, want {want!r}"))
def hook(name, **env):
    e = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}; e.update(env)
    return s.run([os.path.join(H, name)], env=e, stdin=s.DEVNULL, capture_output=True, text=True, timeout=20)

print("session-start.sh")
ef = D + "/env"
r = hook("session-start.sh", CLAUDE_ENV_FILE=ef); ck("writes env file, prints nothing", (r.returncode, r.stdout, os.path.getsize(ef) > 0), (0, "", True))
z = os.path.getsize(ef); hook("session-start.sh", CLAUDE_ENV_FILE=ef); ck("second run does not duplicate", os.path.getsize(ef), z)
r = hook("session-start.sh"); ck("no CLAUDE_ENV_FILE: fails open", (r.returncode, r.stdout), (0, ""))
hook("session-start.sh", CLAUDE_ENV_FILE=D + "/off", CLAUDE_PLUGIN_OPTION_SHELL_FIX="false"); ck("option off: writes nothing", os.path.exists(D + "/off"), False)
open(D + "/keep", "w").write("export A=1\n"); hook("session-start.sh", CLAUDE_ENV_FILE=D + "/keep"); ck("keeps other hooks' lines", open(D + "/keep").read().startswith("export A=1\n"), True)

os.makedirs(D + "/w/u"); open(D + "/w/u/a.py", "w").write("hi\n"); open(D + "/w/u/b.txt", "w").write("hi\n")
CASES = [("unquoted --include", "grep -rl --include=*.py hi u", "u/a.py"), ("unquoted --exclude", "grep -rl --exclude=*.py hi u", "u/b.txt"),
 ("matching glob still expands", "echo u/*.py", "u/a.py"), ("url with ?", "echo http://x/y?a=1", "http://x/y?a=1"),
 ("no match still fails", "ls u/*.zzz 2>/dev/null; [ $? -ne 0 ] && echo failed", "failed"),
 ("timeout expires with 124", "timeout 0.5 sleep 4; echo $?", "124"), ("timeout passes exit code", "timeout 5 sh -c 'exit 7'; echo $?", "7"),
 ("timeout unit suffix", "timeout 0.3s sleep 4; echo $?", "124"), ("timeout -s KILL", "timeout -s KILL 0.3 sleep 4; echo $?", "124"),
 ("timeout -k kills a stubborn child", "timeout -k 0.3 0.3 sh -c 'trap \"\" TERM; while :; do :; done'; echo $?", "124"),
 ("timeout missing command", "timeout 5 nosuchcmd 2>/dev/null; echo $?", "127"), ("timeout keeps stdin", "echo abc | timeout 5 cat", "abc"),
 ("timeout keeps arguments", "timeout 5 printf '%s|' 'a b' c", "a b|c|")]
SH = [x for x in (["zsh", "-f"], ["bash", "--norc"]) if shutil.which(x[0])]
def run(j):
    sh, (name, cmd, want) = j
    r = s.run(sh + ["-c", f'eval "$(cat {ef})"\neval "$1"', "_", cmd], cwd=D + "/w", capture_output=True, text=True, timeout=20)
    return f"{sh[0]}: {name}", (r.stdout.strip() or r.stderr.strip()[:80]), want
with ThreadPoolExecutor(8) as p: R = list(p.map(run, [(a, c) for a in SH for c in CASES]))
for x in R: ck(*x)

print("pre-compact.sh")
r = hook("pre-compact.sh"); ck("silent by default", (r.returncode, r.stdout), (0, ""))
r = hook("pre-compact.sh", CLAUDE_PLUGIN_OPTION_FOCUSED_SUMMARY="true")
ck("opt-in prints instructions within the 10,000-char cap", (r.returncode, "handoff" in r.stdout, len(r.stdout) < 10000), (0, True, True))

print("token-audit.py")
P = D + "/proj/p"; os.makedirs(P)
U = lambda i, c, tid, nm, inp={}: {"type": "assistant", "message": {"id": i, "model": "m", "usage": {"input_tokens": 0, "cache_read_input_tokens": c, "output_tokens": 5}, "content": [{"type": "tool_use", "id": tid, "name": nm, "input": inp}]}}
T = lambda tid, x: {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": tid, "content": x}]}}
L = [{"type": "attachment", "attachment": {"type": "skill_listing", "isInitial": True, "names": ["pl:aa", "bb"], "content": "- pl:aa: SECRETWORD does things\n- bb: other"}},
 {"type": "attachment", "attachment": {"type": "deferred_tools_delta", "addedNames": ["mcp__s1__x", "mcp__s2__y"]}},
 U("m1", 1000, "t1", "Bash", {"command": "x"}), T("t1", "(eval):1: no matches found: *.py"), U("m2", 3000, "t2", "mcp__s1__x"), T("t2", "PRIVATETEXT"),
 U("m3", 3000, "t3", "Skill", {"skill": "bb"}), {"type": "system", "subtype": "compact_boundary", "uuid": "c", "compactMetadata": {"trigger": "auto", "preTokens": 9}}]
for f in ("a", "b"): open(f"{P}/{f}.jsonl", "w").write("\n".join(map(json.dumps, L)) + "\nnot json\n")   # b = resumed copy
r = s.run([sys.executable, H + "/token-audit.py", "--root", D + "/proj"], capture_output=True, text=True, timeout=60); o = r.stdout
line = lambda k: next((l for l in o.splitlines() if l.endswith(k)), "")
ck("runs", (r.returncode, r.stderr), (0, "")); ck("dedupes resumed sessions", "3 API calls" in o, True)
ck("counts glob failures once", "    1  zsh glob matched nothing" in o, True); ck("compaction counted once", "compactions: 1 " in o, True)
ck("flags the unused server", ("UNUSED" in line("s2"), "UNUSED" in line("s1")), (True, False)); ck("flags the unused skill", ("UNUSED" in line("pl"), "UNUSED" in line("bb")), (True, False))
ck("never prints transcript text", any(w in o for w in ("PRIVATETEXT", "SECRETWORD")), False)
r = s.run([sys.executable, H + "/token-audit.py", "--root", D + "/none"], capture_output=True, text=True); ck("no transcripts: exits cleanly", r.returncode, 0)
shutil.rmtree(D, ignore_errors=True)
print(f"\n{n - len(fails)}/{n} passed"); [print("  FAILED:", f) for f in fails]; sys.exit(1 if fails else 0)
