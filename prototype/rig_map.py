#!/usr/bin/env python3
"""
THE SPRAWL RIG // RIG MAP (rig_map.py)
=============================================================================
The rig's self-census: it reads the machine it runs on instead of trusting
a snapshot. Answers from the local store when the core is down; routes
through the core when it is up. Stdlib only — it must work when everything
else is dead.

Commands (REPL or one-shot argv):
  map              the arborescence, ground -> daemons -> council -> you
  daemons [filter] live census of bin/*.py (AST-classified, role hints)
  status           liveness probes: core, bridge, watch-freshness, state
  ask <question>   grounded Q&A: offline = deterministic facts + vault RAG;
                   online = same facts, phrased by the core (never invented)
  vault <query>    vault note scan (>=2-word overlap, top 3)
  ledger [n]       tail of the newest wrist ledger (default 8)
  whoami           the chain from you to the metal, both directions
  help / quit

Doctrine: GIBSONIAN_INVARIANT applies to its own answers — absence is
reported as absent ("No grounded record of that."), never guessed.
"""
import ast
import json
import os
import re
import socket
import sys
import time
import urllib.request
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
BIN_DIR = HOME / "sovereign_rig" / "bin"
VAULT_DIR = HOME / "sovereign_rig" / "vault" / "notes"
SPRAWL_DIR = HOME / ".sprawl"
LEDGER_CANDIDATES = [
    HOME / "sovereign_rig" / "wrist_link_ledger.jsonl",
    HOME / "wrist_link_ledger.jsonl",
    HOME / "sovereign_rig" / "bin" / "wrist_link_ledger.jsonl",
]
LATTICE = SPRAWL_DIR / "synaptic_lattice.json"
BASELINE = SPRAWL_DIR / "persona_baseline.json"
CORE_URL = "http://127.0.0.1:8080"
BRIDGE_PORT = 8765
CORE_MODEL_TAG = "llama-server :8080 (loopback)"

INVARIANT = (
    "CRITICAL SOVEREIGN INVARIANTS:\n"
    "1. ANTI-SYCOPHANCY RULE: no conversational filler.\n"
    "2. IN-CHARACTER: never refer to yourself as an AI assistant.\n"
    "3. SUBSTANCE OVER META: answer from the injected facts only.\n"
    "5. EPISTEMIC SOVEREIGNTY (SUPREME): NEVER fabricate. If the grounded\n"
    "   record is absent or insufficient, state plainly: 'No grounded\n"
    "   record of that.' Terseness is always preferable to invention."
)

# --- probes (short timeouts: the map must never hang) -----------------------

def probe_core(timeout=1.0):
    """llama-server health. Returns (up: bool, detail: str)."""
    try:
        with urllib.request.urlopen(CORE_URL + "/health", timeout=timeout) as r:
            if r.status == 200:
                return True, "HEALTH OK"
            return True, "HTTP %s" % r.status
    except Exception as e:
        return False, str(e)[:60]

def probe_bridge(timeout=0.5):
    try:
        with socket.create_connection(("127.0.0.1", BRIDGE_PORT), timeout=timeout):
            return True, ":%d LISTENING" % BRIDGE_PORT
    except Exception:
        return False, ":%d down" % BRIDGE_PORT

def which_pids():
    """Map of pid -> cmdline for processes now running."""
    out = {}
    for pid_dir in Path("/proc").iterdir():
        if not pid_dir.name.isdigit():
            continue
        try:
            cmd = (pid_dir / "cmdline").read_bytes().replace(
                b"\0", b" ").decode("utf-8", "replace").strip()
        except Exception:
            continue
        if cmd:
            out[pid_dir.name] = cmd
    return out

def newest_ledger():
    for p in LEDGER_CANDIDATES:
        if p.exists():
            return p
    return None

def ledger_freshness():
    p = newest_ledger()
    if not p:
        return None, "no ledger file"
    try:
        age = time.time() - p.stat().st_mtime
        with open(p, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
        return age, "%s (%.0f KB, mtime %.0f min ago)" % (
            p.name, size / 1024.0, age / 60.0)
    except Exception as e:
        return None, str(e)[:50]

# --- ground truth (deterministic, zero-LLM) ---------------------------------

def ground_truth_block():
    lines = []
    n = len(list(VAULT_DIR.glob("*.md"))) if VAULT_DIR.exists() else 0
    lines.append("vault_notes_count: %d" % n)
    core_up, core_det = probe_core()
    lines.append("core: %s (%s)" % ("UP" if core_up else "DOWN", core_det))
    b_up, b_det = probe_bridge()
    lines.append("bridge: %s (%s)" % ("UP" if b_up else "DOWN", b_det))
    if LATTICE.exists():
        try:
            data = json.loads(LATTICE.read_text(encoding="utf-8"))
            nodes = data.get("nodes") or data.get("total_nodes")
            edges = data.get("edges") or data.get("synaptic_connections")
            if isinstance(nodes, (dict, list)):
                nodes = len(nodes)
            if isinstance(edges, (dict, list)):
                edges = len(edges)
            if nodes is not None:
                lines.append("lattice_nodes: %s" % nodes)
            if edges is not None:
                lines.append("lattice_edges: %s" % edges)
        except Exception:
            lines.append("lattice_cache: UNREADABLE (do not speculate)")
    else:
        lines.append("lattice_cache: ABSENT (do not speculate)")
    if BASELINE.exists():
        try:
            b = json.loads(BASELINE.read_text(encoding="utf-8"))
            lines.append("drift_baseline: %d seats, captured %s"
                         % (len(b.get("prompts", {})), b.get("captured", "?")))
        except Exception:
            lines.append("drift_baseline: UNREADABLE")
    else:
        lines.append("drift_baseline: ABSENT (radar captures on first run)")
    age, det = ledger_freshness()
    lines.append("wrist_ledger: %s" % (det or "unknown"))
    return ("[GROUND TRUTH // DETERMINISTIC STATE — quote verbatim, invent "
            "nothing]\n" + "\n".join(lines))

def scan_vault(query_text):
    if not VAULT_DIR.exists():
        return ""
    words = set(re.findall(r"\w{4,}", query_text.lower()))
    matches = []
    for note_path in sorted(VAULT_DIR.glob("*.md"))[:100]:
        try:
            text = note_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if sum(1 for w in words if w in text.lower()) >= 2:
            ls = [l.strip() for l in text.splitlines()
                  if l.strip() and not l.startswith("#")][:3]
            matches.append("- [%s]: %s" % (note_path.name, " ".join(ls)))
            if len(matches) >= 3:
                break
    return ("\n[TRANSLOCATED CANONICAL VAULT CONTEXT]:\n" + "\n".join(matches)
            + "\n") if matches else ""

def ledger_tail(n=8):
    p = newest_ledger()
    if not p:
        return "No grounded record: no wrist ledger file exists."
    rows = []
    try:
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(line)
    except Exception as e:
        return "Ledger unreadable: %s" % e
    out = []
    for line in rows[-n:]:
        try:
            rec = json.loads(line)
            det = rec.get("details", {})
            out.append("%s | %s | hr=%s batt=%s" % (
                str(rec.get("timestamp", "?"))[:19],
                rec.get("type", rec.get("event", "?")),
                det.get("hr", "-"), det.get("battery", det.get("batt", "-"))))
        except Exception:
            out.append(line[:100])
    return "\n".join(out) if out else "Ledger exists but is empty."

# --- daemon census (AST-classified, live-signal annotated) ------------------

LINEAGE_RE = re.compile(
    r"(^sprawl_v[0-9]|_v\d+(_\d+)?$|desktop|web_deck|console|slick|"
    r"cockpit|interceptor|code_spitter|voicebox|voice_plugin|sandbox_runner"
    r"|pipeline_probe|net_island|cortex_mixer|skele_parser|shibboleth"
    r"|trauma|gremlin|ungremlin|scrubber|scrub)")

def classify(path, pids):
    """Returns (klass, hint, live). klass in DAEMON/VERIFY/LINEAGE/TOOL."""
    name = path.name[:-3]
    live = any(name in cmd for cmd in pids.values())
    hint, klass = "", "TOOL"
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        doc = ast.get_docstring(tree) or ""
        hint = doc.strip().splitlines()[0][:72] if doc else ""
        signals = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and any(
                    isinstance(b, ast.Name) and b.id == "Thread"
                    for b in node.bases):
                signals.add("thread")
            if isinstance(node, ast.While) and getattr(node.test, "id", "") == "True":
                signals.add("loop")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in ("bind", "listen"):
                    signals.add("socket")
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = ([a.name for a in node.names]
                        if isinstance(node, ast.Import) else [node.module or ""])
                if any("socket" in m or "http.server" in m for m in mods):
                    signals.add("socket")
        if re.match(LINEAGE_RE, name):
            klass = "LINEAGE"
        elif name.startswith(("test_", "verify_")) or name == "run_test_suite":
            klass = "VERIFY"
        elif ({"loop", "thread"} <= signals or "socket" in signals
                or re.search(r"daemon|listener|watchdog|sentry|bridge|harvest|pipe",
                             (hint + " " + name).lower())):
            klass = "DAEMON"
    except Exception as e:
        hint = "unparsed: %s" % str(e)[:40]
        klass = "TOOL"
    return klass, hint, live

def census(filt=None):
    pids = which_pids()
    rows = []
    if BIN_DIR.exists():
        for p in sorted(BIN_DIR.glob("*.py")):
            klass, hint, live = classify(p, pids)
            if filt and (filt.lower() not in p.name.lower()
                         and filt.lower() not in klass.lower()):
                continue
            rows.append((klass, p.name[:-3], live, hint))
    order = {"DAEMON": 0, "TOOL": 1, "VERIFY": 2, "LINEAGE": 3}
    rows.sort(key=lambda r: (order.get(r[0], 9), r[1]))
    return ["%-7s [%s] %-30s %s" % (k, "LIVE" if lv else "    ", n, h)
            for k, n, lv, h in rows]

# --- ask: offline = facts; online = core phrases the same facts -------------

def ask_online(question, facts, rag):
    payload = json.dumps({
        "messages": [
            {"role": "system", "content": INVARIANT +
             "\n\nYou are RIG MAP, the DreddVictus self-census. Answer ONLY "
             "from the deterministic facts and vault context below. Absence "
             "of a record is answered with: 'No grounded record of that.'"
             "\n\n" + facts + "\n" + rag},
            {"role": "user", "content": question},
        ],
        "temperature": 0.2,
        "max_tokens": 300,
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        CORE_URL + "/v1/chat/completions", data=payload,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None

def cmd_ask(question):
    facts = ground_truth_block()
    rag = scan_vault(question)
    print(facts)
    if rag:
        print(rag.strip())
    up, _ = probe_core()
    if not up:
        print("\nCORE OFFLINE — deterministic facts only (nothing invented).")
        return
    reply = ask_online(question, facts, rag)
    if reply:
        print("\n[CORE SYNTHESIS // grounded in the facts above]\n" + reply)
    else:
        print("\nCore is up but did not answer — facts above stand alone.")

# --- the arborescence -------------------------------------------------------

def cmd_map():
    core_up, _ = probe_core()
    bridge_up, _ = probe_bridge()
    pids = which_pids()
    wl_live = any("wrist_link" in c for c in pids.values())
    cockpit_live = any("sprawl_v9" in c for c in pids.values())
    age, _ = ledger_freshness()
    watch_fresh = age is not None and age < 1800
    watch_det = ("%.0f min ago" % (age / 60.0)) if age is not None else "NO LEDGER"

    def m(up):
        return "●" if up else "○"

    # the diagram computes its counts from disk — never hand-written numbers
    n_bin = len(list(BIN_DIR.glob("*.py"))) if BIN_DIR.exists() else 0

    print("""THE SPRAWL // DREDDVICTUS — LIVE ARBORESCENCE (ground -> you)

GROUND (state at rest)
  ├─ vault/notes ............ %d .md notes (no FTS5 yet — scan is word-overlap)
  ├─ synaptic_lattice.json .. %s (graph cache; counts only into context)
  ├─ ~/.sprawl/ ............. drift baseline · fuel/somatic/auth ledgers · teglon_state
  └─ wrist_link_ledger.jsonl . %s

WRIST (Colin) %s
  Galaxy Watch 6 ── adb :5555 ──> wrist_link.py %s
      ├─ writes HR/battery/inbox  -> wrist_link_ledger.jsonl
      └─ receives /msg pushes     <- bridge inbox

BRIDGE %s  wrist_link.py --port %d
      ↑ WristInboxWatch (cockpit thread) polls the inbox
      ↓ /msg <text> = Sculptor outbound, phage-scrubbed before it leaves

COCKPIT %s  sprawl_v9_test.py (merged v9, Tk 1280x820)
  ├─ interceptor: /msg /kick /vault /drift /accent /ast /status /summon /clear
  ├─ organs: Brunner phage · sycophancy phage (Rung 4) · bin_ast_health (%d
  │          scripts) · accent gate (/msg door, arms at enrollment)
  ├─ PersonaDriftWatch (5 min) ──> persona_baseline.json (speaks on state change)
  └─ LlamaCore (SSE) %s──> CORE %s %s
        fortified prompt = persona + GIBSONIAN_INVARIANT + vault RAG + GROUND TRUTH
        ▼
     COUNCIL (md codex): lib WINTER jack chrome watson COLIN neuro dixie gentry
        | antechamber = QUARANTINED (no edges)

SCULPTOR ── you
  plain text = active chair · commands = deterministic doors · /drift accept = conscious re-baseline
  accent enrollment (user, console) arms the harm-capable doors""" % (
        len(list(VAULT_DIR.glob("*.md"))) if VAULT_DIR.exists() else 0,
        "%.1f MB" % (LATTICE.stat().st_size / 1048576.0) if LATTICE.exists() else "ABSENT",
        watch_det,
        m(watch_fresh),
        "LIVE" if wl_live else "not running",
        m(bridge_up), BRIDGE_PORT,
        m(cockpit_live),
        n_bin,
        m(cockpit_live), m(core_up), CORE_MODEL_TAG,
    ))

def cmd_status():
    up, det = probe_core()
    print("core    %s  %s" % ("● UP  " if up else "○ DOWN", det))
    b, det = probe_bridge()
    print("bridge  %s  %s" % ("● UP  " if b else "○ DOWN", det))
    pids = which_pids()
    wl = [pid for pid, c in pids.items() if "wrist_link" in c]
    ck = [pid for pid, c in pids.items() if "sprawl_v9" in c]
    print("wrist   %s  %s" % (
        "● LIVE" if wl else "○ not running",
        ("pid %s" % ",".join(wl)) if wl else
        "launch: python3 ~/sovereign_rig/bin/wrist_link.py --port 8765"))
    print("cockpit %s  %s" % (
        "● LIVE" if ck else "○ down",
        ("pid %s" % ",".join(ck)) if ck else
        "relaunch happens from the merged build only (standing decision)"))
    age, det = ledger_freshness()
    print("ledger  %s" % (det or "unknown"))
    print(ground_truth_block())

def cmd_daemons(filt=None):
    rows = census(filt)
    if not rows:
        print("No grounded record: no matching scripts in %s." % BIN_DIR)
        return
    print("bin census — %d scripts (AST-classified; LIVE = found in /proc)"
          % len(rows))
    for r in rows:
        print(r)

def cmd_whoami():
    core_up, _ = probe_core()
    print("""YOU (SCULPTOR)
  ↑ thought: plain text -> active chair -> LlamaCore %s -> llama-server :8080 -> seat answer
  ↓ will:    /msg -> phage scrub -> bridge :8765 -> Colin's wrist
  ↔ proof:   /vault /drift /ast /status — deterministic doors, zero LLM
COLIN (watch) -> adb :5555 -> wrist_link.py -> wrist_link_ledger.jsonl -> WristInboxWatch -> YOU""" % (
        "●" if core_up else "○",))

# --- REPL -------------------------------------------------------------------

HELP = """commands:
  map               the arborescence, ground -> daemons -> council -> you
  daemons [filter]  live census of bin/*.py
  status            liveness probes + deterministic ground truth
  ask <question>    grounded Q&A (offline = facts only; online = core phrases)
  vault <query>     vault note scan
  ledger [n]        wrist ledger tail
  whoami            the chain, both directions
  help / quit"""

def dispatch(parts):
    cmd = parts[0].lower()
    rest = parts[1].strip() if len(parts) > 1 else ""
    if cmd in ("quit", "exit"):
        return False
    if cmd == "map":
        cmd_map()
    elif cmd == "daemons":
        cmd_daemons(rest or None)
    elif cmd == "status":
        cmd_status()
    elif cmd == "ask" and rest:
        cmd_ask(rest)
    elif cmd == "vault" and rest:
        rag = scan_vault(rest)
        print(rag.strip() if rag else "No grounded record of that.")
    elif cmd == "ledger":
        try:
            n = int(rest) if rest else 8
        except ValueError:
            n = 8
        print(ledger_tail(n))
    elif cmd == "whoami":
        cmd_whoami()
    elif cmd == "help":
        print(HELP)
    else:
        print("No grounded record of that command.\n" + HELP)
    return True

def main():
    args = [a for a in sys.argv[1:] if a.strip()]
    if args:
        dispatch([" ".join(args[:1])] + [" ".join(args[1:])])
        return
    print("THE SPRAWL // RIG MAP — self-census. 'help' for commands.")
    while True:
        try:
            line = input("rig-map> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if line and not dispatch(line.split(None, 1)):
            return

if __name__ == "__main__":
    main()
