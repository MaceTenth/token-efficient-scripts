#!/usr/bin/env python3
# Where do YOUR tokens go? Reads local Claude Code transcripts and prints aggregates only.
# Local and read-only: no network, never prints conversation text, changes no settings.
#   token-audit.py [--days 30] [--root ~/.claude/projects]
# Token sizes are chars/4 estimates (real counts run higher); API usage figures are exact.
import argparse, glob, json, os, re, time
from collections import Counter, defaultdict
from multiprocessing import Pool

FAIL = {"zsh glob matched nothing": re.compile(r"^(?:\(eval\):\d+:|zsh:\d*:?) ?no matches found:", re.M),
        "`timeout` missing": re.compile(r"^(?:\(eval\):\d+:|zsh:\d*:?|.*line \d+:) ?(?:command not found: timeout|timeout: command not found)", re.M),
        "other command missing": re.compile(r"^(?:\(eval\):\d+:|zsh:\d*:?) ?command not found: (?!timeout)", re.M),
        "illegal/unknown flag": re.compile(r"(?:illegal|invalid|unrecognized) option|unknown primary")}
FIX = {"zsh glob matched nothing", "`timeout` missing"}
est = lambda s: len(s) // 4
def ctx(u): return sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
def text(c):
    if isinstance(c, str): return c
    return " ".join(b.get("text", "") for b in c or [] if isinstance(b, dict))

def one(f):
    calls, order, uses, seen_res = {}, [], {}, {}
    comp, servers, instr, skills = [], defaultdict(set), {}, {}
    sub = f"{os.sep}subagents{os.sep}" in f
    try: fh = open(f, errors="replace")
    except OSError: return None
    with fh:
        for l in fh:
            try: d = json.loads(l)
            except Exception: continue
            if not isinstance(d, dict): continue
            if d.get("subtype") == "compact_boundary":
                m = d.get("compactMetadata") or {}; comp.append((d.get("uuid"), m.get("trigger"), m.get("preTokens") or 0))
            a = d.get("attachment") if d.get("type") == "attachment" else None
            if isinstance(a, dict):
                t = a.get("type")
                if t == "deferred_tools_delta":
                    for n in a.get("addedNames") or []:
                        p = n.split("__")
                        if len(p) >= 3 and p[0] == "mcp": servers[p[1]].add(n)
                elif t == "mcp_instructions_delta":
                    for n, b in zip(a.get("addedNames") or [], a.get("addedBlocks") or []): instr[n] = b
                elif t == "skill_listing" and a.get("isInitial", True):
                    for b in re.split(r"\n(?=- )", a.get("content") or ""):
                        for n in a.get("names") or []:
                            if b.startswith(f"- {n}:") or b.startswith(f"- {n} ") : skills[n] = est(b)
            m = d.get("message")
            if not isinstance(m, dict): continue
            c = m.get("content")
            if d.get("type") == "assistant" and m.get("model") != "<synthetic>":
                i, u = m.get("id"), m.get("usage") or {}
                if i and ctx(u):
                    if i not in calls: order.append(i)
                    calls[i] = (u.get("cache_creation_input_tokens") or 0, u.get("cache_read_input_tokens") or 0,
                                max(u.get("output_tokens") or 0, calls.get(i, (0, 0, 0))[2]), ctx(u), sub)
                for b in c if isinstance(c, list) else []:
                    if b.get("type") == "tool_use":
                        uses[b.get("id")] = (b.get("name") or "?", (b.get("input") or {}).get("skill") if b.get("name") == "Skill" else None)
            elif d.get("type") == "user" and isinstance(c, list):
                for b in c:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in uses:
                        x = text(b.get("content")); n = uses[b["tool_use_id"]][0]
                        img = sum(1 for y in b.get("content") or [] if isinstance(y, dict) and y.get("type") == "image") if isinstance(b.get("content"), list) else 0
                        seen_res[b["tool_use_id"]] = (n, est(x) + 1500 * img, [k for k, r in FAIL.items() if n == "Bash" and len(x) < 6000 and r.search(x)])
    return dict(mt=os.path.getmtime(f), sub=sub, calls=calls, first=calls[order[0]][3] if order else 0, uses=uses, res=seen_res,
                comp=comp, servers={k: list(v) for k, v in servers.items()}, instr=instr, skills=skills)

RARE = 5
def tag(n): return 'UNUSED  ' if not n else 'rare    ' if n < RARE else '        '
def norm(s): return re.sub(r"[^A-Za-z0-9_-]", "_", s)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--days", type=float, default=30)
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects")); o = ap.parse_args()
    F = [f for f in glob.glob(o.root + "/**/*.jsonl", recursive=True) if time.time() - os.path.getmtime(f) < o.days * 86400]
    F.sort(key=os.path.getsize, reverse=True)
    if not F: print(f"no transcripts in the last {o.days:g} days under {o.root}"); return
    with Pool(max(1, (os.cpu_count() or 2) // 2)) as p: X = [x for x in p.imap_unordered(one, F) if x]
    calls, uses, res, comp = {}, {}, {}, {}
    for x in X:                                    # resumed sessions repeat history: dedupe by id
        for k, v in x["calls"].items(): calls.setdefault(k, v)
        uses.update(x["uses"]); res.update(x["res"])
        for i, t, n in x["comp"]: comp[i] = (t, n)
    if not calls: print("transcripts hold no API usage"); return
    med = lambda a: sorted(a)[len(a) // 2] if a else 0
    cw, cr, out = (sum(v[j] for v in calls.values()) for j in range(3))
    main_ctx = [v[3] for v in calls.values() if not v[4]] or [v[3] for v in calls.values()]
    print(f"# Token audit: last {o.days:g} days, {len(X)} transcripts, {len(calls):,} API calls")
    w = [cr * .1, cw * 1.25, out * 5]; t = sum(w) or 1
    print(f"\n## Cost shape (cache read 0.1x, cache write 1.25x, output 5x of input price)")
    print(f"re-reading context {w[0]/t:.0%} | new context {w[1]/t:.0%} | output {w[2]/t:.0%}")
    c = med(main_ctx); first = med([x["first"] for x in X if x["first"] and not x["sub"]])
    print(f"median context per call: {c:,} tokens -> re-reading it for one extra call costs as much as {c//10:,} fresh input tokens")
    print(f"median context at session start: {first:,} tokens")
    trig = Counter(a or "?" for a, _ in comp.values())
    print(f"compactions: {len(comp)} {dict(trig)}, median size before: {med([n for _, n in comp.values()]):,}")

    g = defaultdict(lambda: [0, 0]); bad = Counter()
    for n, k, f in res.values(): g[n][0] += 1; g[n][1] += k; bad.update(f)
    tot = sum(v[1] for v in g.values()) or 1
    print("\n## Tool output (estimated)")
    for n, (a, b) in sorted(g.items(), key=lambda z: -z[1][1])[:8]: print(f"{b/tot:4.0%}  {b:>11,} tok  {a:>6,} calls  {n}")
    print("\n## Shell failures (each usually costs another call)")
    for k, v in bad.most_common(): print(f"{v:>5}  {k}{'  <- fixed by this plugin' if k in FIX else ''}")
    if not bad: print("none")

    print("\n## Startup context: what loaded in the latest session, and was it used?")
    last = max((x for x in X if not x["sub"] and x["skills"]), key=lambda x: x["mt"], default=None)
    if not last: print("no skill or tool listing found in these transcripts"); return
    name_of = {}
    for n, b in last["instr"].items():
        m = re.search(r'This connector is named "([^"]+)"', b)
        if m: name_of[norm(n)] = m.group(1)
    used = Counter(); sk = Counter()
    for n, s in uses.values():
        p = n.split("__")
        if len(p) >= 3 and p[0] == "mcp": used[p[1]] += 1
        if s: sk[s] += 1
    rows = defaultdict(lambda: [0, 0])
    for s, ns in last["servers"].items(): rows[s][0] += sum(est(n) + 1 for n in ns); rows[s][1] = len(ns)
    for n, b in last["instr"].items(): rows[norm(n)][0] += est(b)
    print("\nMCP servers and connectors (tool names + instructions):")
    for s, (k, n) in sorted(rows.items(), key=lambda z: -z[1][0]):
        print(f"{k:>6,} tok  {n:>3} tools  used {used[s]:>5}x  {tag(used[s])}{name_of.get(s, s)}")
    G = defaultdict(lambda: [0, 0, 0])
    for n, k in last["skills"].items():
        q = n.split(":")[0] if ":" in n else "(personal, project or bundled) " + n
        G[q][0] += k; G[q][1] += 1; G[q][2] += sum(v for a, v in sk.items() if a == n)
    print("\nSkills (listing text, grouped by plugin):")
    for q, (k, n, u) in sorted(G.items(), key=lambda z: -z[1][0]):
        print(f"{k:>6,} tok  {n:>3} skills  used {u:>4}x  {tag(u)}{q}")
    every = [(k, used[s]) for s, (k, _) in rows.items()] + [(k, u) for k, _, u in G.values()]
    un = sum(k for k, u in every if not u); ra = sum(k for k, u in every if 0 < u < RARE)
    print(f"\nall listed: ~{sum(k for k, _ in every):,} tok | unused: ~{un:,} ({un/c:.1%} of a median call) | used under {RARE} times: ~{ra:,} ({ra/c:.1%})")
    print("'Unused' means no recorded call. Hooks, slash commands typed by you, and seasonal tools are not counted.")
if __name__ == "__main__": main()
