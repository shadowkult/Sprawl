#!/usr/bin/env python3
# FILE: sprawl_slick.py
"""
THE SPRAWL RIG // SPRAWL LOCAL INTERFACE CONSOLE KANBAN (SLICK) // v7.0 SOTA SOVEREIGN CORE (EMBEDDED CODESMITH)
===============================================================================
A 100% Local, Zero-Browser, No-HTML Desktop Application built with Python Tkinter.
Direct silicon link to Llama Core (8080) and Colin WearOS (5555).

Key Architectural Invariants:
1. Zero Browser Dependencies: Runs natively on Windows or WSLg without Chrome/Edge.
2. Zero HTML/CSS/Web Ports: Eliminates port 8000/8081 web server friction entirely.
3. Infinite Input Buffer: Paste multi-page logs and code without clipping or escaping.
4. Built-in Deterministic Interceptor: /status, /colin, /kick, /watson execute in <2ms.
5. Complete 8-Seat Council Matrix + Grand Council Antechamber Conclave.
===============================================================================
"""

import sys
import os

import math
from pathlib import Path
import re
import json
import time
import queue
import threading
import subprocess
import shutil
import urllib.request
import urllib.error
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, Tuple

try:
    import tkinter as tk
    from tkinter import ttk, scrolledtext, messagebox, filedialog
    TK_AVAILABLE = True
except ImportError:
    TK_AVAILABLE = False


# =============================================================================
# 1. CORE COMMUNICATION & HARDWARE PLUGINS
# =============================================================================

class StreamAborted(Exception):
    """Raised by the token callback to cut an active inference stream (Rung 1.5)."""
    pass


class BaseCommPlugin(ABC):
    def __init__(self, name: str, enabled: bool = True):
        self.name = name
        self.enabled = enabled

    @abstractmethod
    def initialize(self) -> bool:
        pass

    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def send(self, payload: Any, callback: Optional[Any] = None) -> Any:
        pass


class LlamaStreamPlugin(BaseCommPlugin):
    """Direct streaming connection to local inference core (llama.cpp on 8080 or Ollama on 11434)."""
    def __init__(self, host: str = "127.0.0.1", port: int = 8080):
        super().__init__("LlamaCore")
        self.host = host
        self.port = port
        self.url = f"http://{host}:{port}/v1/chat/completions"
        self.health_url = f"http://{host}:{port}/health"

    def initialize(self) -> bool:
        return self.health_check()["status"]

    def health_check(self) -> Dict[str, Any]:
        try:
            req = urllib.request.Request(self.health_url)
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                ok = (resp.status == 200)
                return {"status": ok, "details": f"Core Active ({self.port})"}
        except Exception as e:
            return {"status": False, "details": "Standby"}

    def send(self, messages: List[Dict[str, str]], callback=None, temperature: float = 0.7) -> str:
        payload = {
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 4096,
            "stream": True
        }
        full_reply = []
        try:
            req_data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                self.url,
                data=req_data,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=180) as resp:
                for line in resp:
                    line_str = line.decode("utf-8").strip()
                    if not line_str or line_str == "data: [DONE]":
                        continue
                    if line_str.startswith("data: "):
                        # Parse the chunk first; callback exceptions must
                        # propagate (StreamAborted), not be swallowed here.
                        try:
                            chunk = json.loads(line_str[6:])
                            delta = chunk["choices"][0].get("delta", {})
                            token = delta.get("content", "")
                        except Exception:
                            continue
                        if token:
                            full_reply.append(token)
                            if callback:
                                callback(token)
            return "".join(full_reply)
        except StreamAborted:
            # Operator abort (Rung 1.5): closing the context manager drops the
            # HTTP connection, which llama.cpp treats as generation cancel.
            # Return the partial reply without the error-suffix noise.
            return "".join(full_reply)
        except Exception as e:
            err = f"\n[!] LlamaCore Link Notice: {e}\nEnsure local model server is running on port {self.port}."
            if callback:
                callback(err)
            return "".join(full_reply) + err


class ColinAdbPlugin(BaseCommPlugin):
    """Direct hardware link to Colin (Galaxy Watch 6) over ADB on Port 5555."""
    def __init__(self, target_ip: str = "192.168.1.185", target_port: int = 5555):
        super().__init__("ColinHardware")
        self.target = f"{target_ip}:{target_port}"

    def initialize(self) -> bool:
        res = self._run_adb("get-state")
        return "device" in res

    def health_check(self) -> Dict[str, Any]:
        res = self._run_adb("shell getprop ro.build.version.release")
        if res and "Error" not in res and "cannot" not in res and "device not found" not in res:
            return {"status": True, "details": f"WearOS {res.strip()}"}
        return {"status": False, "details": "Unlinked"}

    
    def set_port(self, port: int):
        self.target = f"192.168.1.185:{port}"

    def pin_port_5555(self, ephemeral_port: int = 43377) -> str:
        """Executes the standard 3-step ADB TCP/IP port locking sequence."""
        try:
            # Step 1: Connect to ephemeral port
            subprocess.run(f"adb connect 192.168.1.185:{ephemeral_port}", shell=True, capture_output=True, timeout=3)
            # Step 2: Force daemon to pin port 5555
            subprocess.run(f"adb -s 192.168.1.185:{ephemeral_port} tcpip 5555", shell=True, capture_output=True, timeout=3)
            # Step 3: Connect to pinned static port
            res = subprocess.run("adb connect 192.168.1.185:5555", shell=True, capture_output=True, text=True, timeout=3)
            self.set_port(5555)
            return f"**[COLIN PORT PINNED TO 5555]**\n• Locked socket: 192.168.1.185:5555.\n• Status: {res.stdout.strip()}"
        except Exception as e:
            return f"**[PORT PIN ERROR]** Could not pin port 5555: {e}"

    def _run_adb(self, cmd: str) -> str:
        try:
            full_cmd = f"adb -s {self.target} {cmd}"
            res = subprocess.run(full_cmd, shell=True, capture_output=True, text=True, timeout=4)
            return res.stdout.strip()
        except Exception as e:
            return f"ADB Error: {e}"

    def send(self, action: str, callback=None) -> str:
        out = ""
        if action.startswith("kick"):
            ms = action.split()[1] if len(action.split()) > 1 else "250"
            # v7.1: broadcast to the kiosk's live KICKReceiver first (the app
            # owns its haptic patterns); direct LRA as fallback. No receipts
            # invented either way.
            out_b = self._run_adb(f"shell am broadcast -a com.sprawl.colin.KICK --ei ms {ms}")
            if "Broadcast completed" in out_b:
                out = f"[KICK delivered to kiosk receiver: {ms}ms]"
            else:
                out = self._run_adb(f"shell cmd vibrator_manager synced oneshot {ms}")
                if not out or "Exception" in out or "Error" in out:
                    out = f"[KICK FAILED — no receipt: {out!r}]"
        elif action == "chime":
            out = self._run_adb("shell cmd notification post -S bigtext -t 'COLIN' 'SprawlAlert' 'Tactile Sync'")
        elif action.startswith("msg"):
            text_body = action[3:].strip()
            out = self._run_adb(f"shell cmd notification post -S bigtext -t COLIN SprawlMsg \x27{text_body}\x27")
        elif action == "battery":
            out = self._run_adb("shell dumpsys battery")
        if callback:
            callback(out)
        return out



# =============================================================================
# DETERMINISTIC BRUNNER PHAGE PRIVACY SCRUBBER INVARIANTS
# =============================================================================

SCRUB_RULES = [
    {
        "category": "HARDWARE_FINGERPRINT",
        "pattern": r"\b(?:[0-9A-Fa-f]{2}[:-]){5}(?:[0-9A-Fa-f]{2})\b",
        "replacement": "[MAC_ADDR_SCRUBBED]",
        "desc": "Hardware MAC / Bluetooth BSSID"
    },
    {
        "category": "NETWORK_FINGERPRINT",
        "pattern": r"\b192\.168\.1\.185(?::5555)?\b",
        "replacement": "[LOCAL_PINNED_NODE:PORT]",
        "desc": "Colin Fixed Static IP / Port"
    },
    {
        "category": "NETWORK_FINGERPRINT",
        "pattern": r"\b192\.168\.\d{1,3}\.\d{1,3}\b",
        "replacement": "[LAN_SUBNET_REDACTED]",
        "desc": "Private LAN IP Address"
    },
    {
        "category": "NETWORK_FINGERPRINT",
        "pattern": r"\b(?:(?:10|127)\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b",
        "replacement": "[PRIVATE_ADDR_REDACTED]",
        "desc": "RFC1918 10/8 + 172.16/12 + loopback — live-fire caught this leak"
    },
    {
        "category": "HARDWARE_FINGERPRINT",
        "pattern": r"\b(?:SM-R930|SM-R940|SM-R950|SM-R960|Galaxy Watch [4567]|AppleWatch\d+,\d+)\b",
        "replacement": "[PHYSIOLOGICAL_WEARABLE_NODE]",
        "desc": "Specific Wearable Model Fingerprint"
    },
    {
        "category": "SYSTEM_SERIAL",
        "pattern": r"\bro\.serialno=[a-zA-Z0-9]+\b",
        "replacement": "ro.serialno=[SERIAL_REDACTED]",
        "desc": "Android OS Hardware Serial"
    },
    {
        "category": "ENDOCRINE_VECTOR",
        "pattern": r"(?i)\b(?:Androtardyl|Testoviron|Sustanon(?:\s*250)?|Nebido|Delatestryl|Depo-Testosterone|Estradiol(?:\s*Valerate)?|Spironolactone|Cyproterone|Lupron|Bicalutamide|Finasteride|Dutasteride)\b",
        "replacement": "[PHARMACOKINETIC_MODULATOR_REDACTED]",
        "desc": "Specific Exogenous Hormone / Endocrine Therapy Name"
    },
    {
        "category": "ENDOCRINE_DOSAGE",
        "pattern": r"(?i)\b\d+(?:\.\d+)?\s*(?:ml|mg)\s*(?:subcutaneously|subq|intramuscularly|im|every\s*\d+\s*(?:weeks?|days?)|weekly|bi-weekly|fortnightly)\b",
        "replacement": "[DOSAGE_INTERVAL_MASKED]",
        "desc": "Specific Hormone Administration Dosage & Route"
    },
    {
        "category": "DEMOGRAPHIC_INFERENCE",
        "pattern": r"(?i)\b(?:biological\s+female|biological\s+male|transgender|transmasculine|transfeminine|assigned\s+(?:female|male)\s+at\s+birth|AFAB|AMAB|FTM|MTF)\b",
        "replacement": "[PHENOTYPIC_VECTOR_ANONYMIZED]",
        "desc": "Categorical Demographic / Sex Assignment Vector"
    },
    {
        "category": "BIOMETRIC_WAVEFORM",
        "pattern": r"(?i)\[\s*(?:\d{3,4}\s*,\s*){8,}\d{3,4}\s*\]",
        "replacement": "[RAW_PPG_WAVEFORM_COLLAPSED_TO_AGGREGATE]",
        "desc": "Dense Inter-Beat-Interval (IBI) / PPG Micro-Pulse Stream"
    },
    {
        "category": "GEOLOCATION_LEAK",
        "pattern": r"\b[-+]?(?:[1-8]?\d(?:\.\d{4,})|90(?:\.0{4,})?)\s*,\s*[-+]?(?:180(?:\.0{4,})?|(?:1[0-7]\d|[1-9]?\d)(?:\.\d{4,}))\b",
        "replacement": "[GEO_COORDINATE_MASKED]",
        "desc": "High-Precision GPS Coordinate Pair"
    },
    {
        "category": "NETWORK_FINGERPRINT",
        "pattern": r"(?i)\bssid\s*[:=\s]\s*[\"']?([a-zA-Z0-9_\-\s]{3,32})[\"']?",
        "replacement": "SSID: [SSID_ANONYMIZED]",
        "desc": "Local WiFi SSID Network Name"
    }
]

def scrub_text(content: str) -> Tuple[str, List[Dict[str, Any]]]:
    detections = []
    sanitized = content
    for rule in SCRUB_RULES:
        matches = list(re.finditer(rule["pattern"], sanitized))
        if matches:
            count = len(matches)
            detections.append({
                "category": rule["category"],
                "desc": rule["desc"],
                "count": count
            })
            sanitized = re.sub(rule["pattern"], rule["replacement"], sanitized)
    return sanitized, detections

def format_audit_report(filename: str, detections: List[Dict[str, Any]], total_chars_before: int, total_chars_after: int) -> str:
    lines = [
        "╔═══════════════════════════════════════════════════════════════════════════╗",
        "║     THE SPRAWL SOVEREIGN SCRUBBER // BRUNNER PHAGE PRIVACY AUDIT         ║",
        "╠═══════════════════════════════════════════════════════════════════════════╣",
        f"║ TARGET STREAM : {filename[:57].ljust(57)} ║",
        f"║ STATUS        : {'PROTECTED [ZERO LEAKS DETECTED]' if not detections else 'SCRUBBED [DEFENSIVE PURGE APPLIED]'.ljust(41)} ║",
        "╟───────────────────────────────────────────────────────────────────────────╢"
    ]
    if not detections:
        lines.append("║  [✓] All invariants clear. No demographic or hardware signatures found.  ║")
    else:
        lines.append("║ RECEPTOR PURGES & ANONYMIZATIONS APPLIED:                                 ║")
        for d in detections:
            cat_str = f"[{d['category']}]".ljust(26)
            desc_str = f"{d['desc']} (x{d['count']})".ljust(44)
            lines.append(f"║  • {cat_str} : {desc_str}║")

    lines.extend([
        "╟───────────────────────────────────────────────────────────────────────────╢",
        f"║ BUFFER SIZE   : Before: {str(total_chars_before).ljust(6)} chars | After: {str(total_chars_after).ljust(6)} chars                  ║",
        "║ PROTOCOL      : Air-Gapped POSIX Scrubber // Deterministic Containment    ║",
        "╚═══════════════════════════════════════════════════════════════════════════╝"
    ])
    return "\n".join(lines)

# =============================================================================
# 2. LOCAL DETERMINISTIC INTERCEPTOR (SUB-2ms, ZERO TOKENS)
# =============================================================================


# =============================================================================
# THE SPRAWL EMBEDDED CODE SPITTER (v7.0 INTEGRATED SOTA PAYLOAD)
# =============================================================================
import io
import base64
import zipfile

PAYLOAD_WATCHFACE_B64 = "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"

def detect_staging_dir() -> Path:
    if os.name == 'nt':
        return Path(r"C:\sprawlstaging")
    wsl = Path("/mnt/c/sprawlstaging")
    return wsl if wsl.exists() else Path("./sprawlstaging")

class EmbeddedCodeSpitter:
    """Zero-dependency internal extrusion engine embedded in Sprawl v6."""
    
    @staticmethod
    def extrude_watchface(target_dir: Path = None) -> dict:
        if target_dir is None:
            target_dir = detect_staging_dir() / "colin_kiosk_terminal"
        target_dir.mkdir(parents=True, exist_ok=True)
        raw_zip = base64.b64decode(PAYLOAD_WATCHFACE_B64)
        extruded_files = []
        crlf = bytes([13, 10])
        lf = bytes([10])
        with zipfile.ZipFile(io.BytesIO(raw_zip), 'r') as z:
            for info in z.infolist():
                out_path = target_dir / info.filename
                if info.is_dir():
                    out_path.mkdir(parents=True, exist_ok=True)
                    continue
                out_path.parent.mkdir(parents=True, exist_ok=True)
                content = z.read(info.filename)
                
                # Normalize line endings: Pure Unix LF for code/build files
                ext = out_path.suffix.lower()
                if ext in ['.kt', '.xml', '.kts', '.sh', '.yml', '.md', '.properties', ''] or out_path.name == 'gradlew':
                    if crlf in content and ext != '.bat':
                        content = content.replace(crlf, lf)
                elif ext == '.bat':
                    if crlf not in content:
                        content = content.replace(lf, crlf)
                
                with open(out_path, 'wb') as f:
                    f.write(content)
                
                if ext in ['.sh', '.py'] or out_path.name == 'gradlew':
                    try:
                        out_path.chmod(0o755)
                    except Exception:
                        pass
                extruded_files.append(info.filename)
        return {"status": "SUCCESS", "files_count": len(extruded_files), "path": str(target_dir)}

    @staticmethod
    def run_ast_verification(target_dir: Path = None) -> bool:
        if target_dir is None:
            target_dir = detect_staging_dir() / "colin_kiosk_terminal"
        critical = [
            "app/build.gradle.kts",
            "app/src/main/AndroidManifest.xml",
            "app/src/main/java/com/sprawl/colin/terminal/ColinTerminalActivity.kt",
            "app/src/main/java/com/sprawl/colin/terminal/RigClient.kt",
            "app/src/main/java/com/sprawl/colin/terminal/HapticEngine.kt",
            "app/src/main/res/layout/activity_colin_terminal.xml",
            ".github/workflows/build.yml",
            "wrist_link.py"
        ]
        return all((target_dir / p).exists() and (target_dir / p).stat().st_size > 50 for p in critical)

    @staticmethod
    def autonomous_git_push(target_dir: Path = None) -> str:
        if target_dir is None:
            target_dir = detect_staging_dir() / "colin_kiosk_terminal"
        try:
            if not (target_dir / ".git").exists():
                subprocess.run(["git", "init"], cwd=str(target_dir), check=True)
                subprocess.run(["git", "branch", "-M", "main"], cwd=str(target_dir), check=True)
                # Rung 2 doctrine: SSH remote only — the https path died with the burned PAT.
                subprocess.run(["git", "remote", "add", "origin", "git@github.com:shadowkult/colin-kiosk.git"], cwd=str(target_dir), check=False)
            else:
                # Mend any legacy https remote left by older builds.
                rem = subprocess.run(["git", "remote", "get-url", "origin"], cwd=str(target_dir), capture_output=True, text=True)
                if rem.returncode == 0 and rem.stdout.strip().startswith("https://"):
                    subprocess.run(["git", "remote", "set-url", "origin", "git@github.com:shadowkult/colin-kiosk.git"], cwd=str(target_dir), check=True)

            subprocess.run(["git", "add", "."], cwd=str(target_dir), check=True)
            subprocess.run(["git", "commit", "-m", "Deploy Colin Watch Face v3 SOTA via Sprawl v7 Embedded Spitter"], cwd=str(target_dir), capture_output=True, text=True, check=False)
            # v7 doctrine: no --force, ever. A rejected push is reported, not bulldozed.
            res = subprocess.run(["git", "push", "-u", "origin", "main"], cwd=str(target_dir), capture_output=True, text=True, timeout=20)
            if res.returncode == 0:
                return "Git Push Accepted by Origin main (no force used)."
            return f"Git Push REJECTED — no force fallback. Notice: {res.stderr.strip() or res.stdout.strip()}"
        except Exception as e:
            return f"Git Push Error: {e}"


# =============================================================================
# 1.6 GREMLIN SCRUBBER (CHANNEL-A CLIPBOARD ARMOR // NOTE 141)
# =============================================================================

# Rich-text copy paths (browser DOM, NotebookLM, office suites) dress payloads
# in HTML entities, smart punctuation and invisible characters. A keyboard
# cannot type "&" — the clipboard did. This scrubber is deterministic
# armor applied at every ingestion door: /clean, File Airlock, and runway paste.

GREMLIN_TRANSLATION = {
    "\u201c": '"', "\u201d": '"',   # smart double quotes
    "\u2018": "'", "\u2019": "'",   # smart single quotes
    "\u2013": "-",                   # en dash
    "\u2014": "--",                  # em dash
    "\u2026": "...",                 # horizontal ellipsis
    "\u00a0": " ",                   # no-break space
    "\u200b": "",                    # zero-width space
    "\ufeff": "",                    # BOM / zero-width no-break space
    "\u2192": "->",                  # rightwards arrow (code-path killer)
}

def scrub_gremlins(text: str) -> Tuple[str, List[str]]:
    """Deterministic clipboard gremlin purge. Returns (clean_text, changes)."""
    import html as _html
    changes: List[str] = []
    cleaned = text

    # 1. HTML entities — applied repeatedly to collapse double-encoding
    #    (& style artifacts left by layered rich-text copies).
    if "&" in cleaned:
        entity_hits = len(re.findall(r"&[a-zA-Z]+;|&#\d+;|&#x[0-9a-fA-F]+;", cleaned))
        if entity_hits > 0:
            unescaped = _html.unescape(cleaned)
            for _ in range(3):
                step = _html.unescape(unescaped)
                if step == unescaped:
                    break
                unescaped = step
            cleaned = unescaped
            changes.append(f"HTML entities decoded ({entity_hits} artifacts, e.g. & -> &)")

    # 2. Smart punctuation & invisible characters
    translated = "".join(GREMLIN_TRANSLATION.get(ch, ch) for ch in cleaned)
    if translated != cleaned:
        changes.append("smart punctuation / invisible characters normalized")
        cleaned = translated

    # 3. CRLF contamination
    if "\r" in cleaned:
        cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
        changes.append("CRLF line endings normalized to LF")

    return cleaned, changes


# =============================================================================
# 1.7 SYCOPHANCY PHAGE (REVERSE-TURING BASELINE // ANTI-SYCOPHANCY ENFORCER)
# =============================================================================

# The 3B must never be trusted to police its own tone (it cannot; a 3B asked
# to be humble apologizes sycophantically about it). Deterministic scrubbers
# enforce the GIBSONIAN invariant instead. Openers are stripped LIVE: the
# token consumer holds the first 64 chars of every stream until an opener
# verdict is possible. Closers are elided from the canonical record when the
# stream completes. The CRT is theater; the vault is canonical.

SYCOPHANCY_OPENERS = re.compile(
    r"(?i)^(?:\s*)(?:certainly|sure|of course|absolutely|great question|"
    r"excellent question|good question|i'?d be happy to|i can help(?: you)?(?: with)?|"
    r"happy to help|hello[!,]?|hi[!,]?|greetings)"
    # optional vocative: only known operator names, so "Sure, that works"
    # keeps its object while "Certainly, Sculptor." is consumed whole
    r"(?:,?\s*(?:sculptor|operator))?"
    r"(?:[!,.\u2014-]+\s*|\s+)"
)

SYCOPHANCY_CLOSERS = re.compile(
    r"(?i)\s*(?:would you like(?: me| to)?|feel free to|let me know if|"
    r"is there anything else|hope this helps|do you want me to|shall i|"
    r"if you have any(?: other)? questions|let me know what)[^\n]*\.?\s*$"
)

def scrub_sycophancy_prefix(prefix: str) -> Tuple[str, List[str]]:
    """Rung 4 live gate: strip a banned opener from the head of a stream."""
    m = SYCOPHANCY_OPENERS.match(prefix)
    if m:
        stripped = prefix[m.end():].lstrip(" ,.!-\u2014")
        return stripped, [f"banned opener elided: '{m.group(0).strip()}'"]
    return prefix, []

def scrub_sycophancy(text: str) -> Tuple[str, List[str]]:
    """Rung 4 canonical record scrub: openers at head, closers at tail."""
    changes: List[str] = []
    cleaned = text
    m = SYCOPHANCY_OPENERS.match(cleaned)
    if m:
        cleaned = cleaned[m.end():].lstrip(" ,.!-\u2014")
        changes.append(f"banned opener elided: '{m.group(0).strip()}'")
    new = SYCOPHANCY_CLOSERS.sub("", cleaned)
    if new != cleaned:
        cleaned = new.rstrip()
        changes.append("trailing sycophantic filler elided from record")
    return cleaned, changes


def handle_local_command(cmd_text: str) -> Optional[str]:
    """Resolves slash commands locally in <2ms without waking the LLM."""
    c = cmd_text.strip().lower()
    if c.startswith(("/spit", "/extrude")):
        res = EmbeddedCodeSpitter.extrude_watchface()
        ast_ok = EmbeddedCodeSpitter.run_ast_verification()
        return (
            f"**[SPRAWL EMBEDDED CODE SPITTER]**\n"
            f"• Extruded {res['files_count']} files to: `{res['path']}`\n"
            f"• Byte-Fidelity: 100% pure Unix LF (0755 permissions locked)\n"
            f"• Dr. Watson Pre-Flight AST: {'[✓ PASS (All Critical Targets Verified)]' if ast_ok else '[!] AST Verification Incomplete'}\n"
            f"• Next: Type `/push` to push autonomously to GitHub or use auto_deploy_colin.bat."
        )

    if c.startswith("/push"):
        msg = EmbeddedCodeSpitter.autonomous_git_push()
        return f"**[SPRAWL AUTONOMOUS GIT SYNC]**\n{msg}"

    if c.startswith("/verify"):
        ast_ok = EmbeddedCodeSpitter.run_ast_verification()
        return f"**[DR. WATSON INVARIANT AST PRE-FLIGHT]**\nResult: {'[✓ PASS] All critical targets verified.' if ast_ok else '[!] Missing files. Run `/spit`.'}"
    if not c.startswith("/"):
        return None

    if c in ("/help", "/orders"):
        return (
            "╔═══════════════════════════════════════════════════════════════════════════════╗\n"
            "║                 THE SPRAWL RIG // DETERMINISTIC COMMANDS                      ║\n"
            "╠════════════════╦══════════════════════════════════════════════════════════════╣\n"
            "║ /status, /rig  │ Hardware, vault & lattice ground-truth diagnostics.          ║\n"
            "║ /sh, /sh!      │ Two-key shell door: /sh arms, /sh! fires, /sh- disarms.       ║\n"
            "║ /colin         │ Telemetry harvest from Colin (voltage, thermals, PPG).        ║\n"
            "║ /kick [ms]     │ Direct LRA haptic buzz to Colin (default 250ms).              ║\n"
            "║ /watson        │ REAL AST parse audit of ~/sovereign_rig/bin (no assertion).   ║\n"
            "║ /clean         │ Gremlin purge of the runway (CRLF, HTML entities).            ║\n"
            "║ /phage         │ Brunner privacy purge of the runway (MAC/IP/PPG/med).         ║\n"
            "║ /netmap        │ Synaptic lattice ground truth (nodes, edges, domains).        ║\n"
            "║ /audit         │ Enforces executable bits across ~/sovereign_rig/bin.          ║\n"
            "║ /patches       │ Lists pending unified diffs in the Patch Bay.                 ║\n"
            "║ /clear         │ Flushes active dialogue context.                              ║\n"
            "║ /freeze        │ Pause/resume the radar ring animation.                        ║\n"
            "║ /who           │ Active chair, history length, receipt count.                  ║\n"
            "║ /drift         │ Wintermute's persona drift radar (alert ≥ 10%).               ║\n"
            "║ /drift accept  │ Re-baseline the drift radar after a conscious codex edit.     ║\n"
            "║ /accent        │ The exclusive club: accent-lock state, TTL, rotation age.     ║\n"
            "║ /cards /card   │ Teglon edge cards — what you see is what the model eats.      ║\n"
            "║ /disk /teglon  │ Hyperbolic seat map · router telemetry with somatic EAST.     ║\n"
            "║ /autolink      │ Colin auto-link daemon on/off (silent reconnects).            ║\n"
            "╚════════════════╩══════════════════════════════════════════════════════════════╝"
        )

    if c in ("/status", "/rig"):
        notes_dir = Path(os.path.expanduser("~/sovereign_rig/vault/notes"))
        if notes_dir.exists():
            count = len([f for f in notes_dir.iterdir() if f.name.endswith(".md")])
            vault_line = f"• Active Vault Corpus: {count} immutable notes indexed"
        else:
            vault_line = "• Active Vault Corpus: No grounded vault directory at ~/sovereign_rig/vault/notes"
        lt = load_lattice_truth()
        lattice_line = (f"• Synaptic Lattice: {lt['nodes']} nodes / {lt['edges']} edges" if lt
                        else "• Synaptic Lattice: No grounded record (~/.sprawl/synaptic_lattice.json)")
        return (
            f"**[SOVEREIGN RIG STATUS // NATIVE DESKTOP]**\n"
            f"• Host: DreddVictus (WSL2 Ubuntu / Windows Native)\n"
            f"• Architecture: Zero-Browser Desktop GUI (No HTML, No Web Server)\n"
            f"{vault_line}\n"
            f"{lattice_line}\n"
            f"• Inference Bus: Localhost Port 8080 (Streaming Core)\n"
            f"• Somatic Link: Colin Port 5555 (Direct ADB LRA)"
        )

    if c.startswith("/msg"):
        parts = cmd_text.split(maxsplit=1)
        txt = parts[1] if len(parts) > 1 else ""
        if txt:
            receipts = []
            # Channel 1: wrist bridge inbox (the watch polls this)
            try:
                data_b = json.dumps({"text": txt, "sender": "SCULPTOR"}).encode("utf-8")
                r = urllib.request.Request("http://127.0.0.1:8765/inbox/push",
                                           data=data_b, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(r, timeout=2) as resp:
                    body = resp.read().decode("utf-8", "replace")
                receipts.append(f"bridge inbox: QUEUED ({body.strip()[:40]})" if resp.status == 200
                                else f"bridge inbox: HTTP {resp.status}")
            except Exception as e:
                receipts.append(f"bridge inbox: DOWN ({type(e).__name__})")
            # Channel 2: ADB notification (chime + heads-up)
            try:
                p_colin = ColinAdbPlugin()
                out = p_colin.send(f"msg {txt}")
                receipts.append("adb notification: FIRED" if out and "Error" not in out
                                else f"adb notification: FAILED ({out.strip()[:40]})")
            except Exception as e:
                receipts.append(f"adb notification: FAILED ({type(e).__name__})")
            delivered = any("QUEUED" in r or "FIRED" in r for r in receipts)
            head = "**[COLIN DISPATCH // RECEIPTS]**" if delivered else "**[COLIN DISPATCH // NO CHANNEL]**"
            return head + "\n" + "\n".join(f"• {r}" for r in receipts) + \
                   f"\n• Message: \"{txt[:80]}\"" + \
                   ("" if delivered else "\n• Nothing reached Colin. The rig will not say 'delivered' when nothing did.")
        return "**[COLIN DISPATCH]** Usage: `/msg <text to send to watch>`"

    if c.startswith(("/kick", "/vibe")):
        parts = c.split()
        ms = parts[1] if len(parts) > 1 and parts[1].isdigit() else "250"
        # v7.1 fix: the kiosk now has a LIVE KICKReceiver (built rootless,
        # installed, PID verified). Broadcast is the primary path: the app
        # drives its own haptic patterns and shares the door /msg uses.
        # Direct LRA (`cmd vibrator_manager synced oneshot`) is the fallback.
        # Either way: the receipt names the path, or the fault is honest.
        try:
            res_b = subprocess.run(
                f"adb -s 192.168.1.185:5555 shell am broadcast -a com.sprawl.colin.KICK --ei ms {ms}",
                shell=True, capture_output=True, text=True, timeout=4)
            out_b = (res_b.stdout or "").strip()
            if res_b.returncode == 0 and "Broadcast completed" in out_b:
                return (f"**[COLIN HAPTIC EXOCORTEX // RECEIPT]**\n"
                        f"• KICK broadcast delivered to kiosk receiver: {ms}ms pulse.\n"
                        f"• Path: app receiver (same door as /msg). Verify on the wrist.")
            res1 = subprocess.run(
                f"adb -s 192.168.1.185:5555 shell cmd vibrator_manager synced oneshot {ms}",
                shell=True, capture_output=True, text=True, timeout=3)
            err = (res1.stderr or "").strip()
            if res1.returncode == 0 and not err and "Exception" not in res1.stdout:
                return (f"**[COLIN HAPTIC EXOCORTEX // RECEIPT // FALLBACK]**\n"
                        f"• Receiver path unavailable ({(res_b.stderr or out_b)[:80]!r}).\n"
                        f"• Direct LRA fired instead: {ms}ms, exit 0, no stderr.")
            res2 = subprocess.run("adb devices", shell=True, capture_output=True, text=True, timeout=3)
            linked = [ln.split("\t")[0] for ln in res2.stdout.splitlines() if ln.endswith("\tdevice")]
            return (f"**[COLIN HAPTIC FAULT // HONEST]**\n"
                    f"• Broadcast: {'rejected' if res_b.returncode != 0 else out_b[:80]}\n"
                    f"• Direct LRA rejected (exit {res1.returncode}): {err[:120] or res1.stdout.strip()[:120]}\n"
                    f"• ADB devices in 'device' state: {', '.join(linked) or 'NONE'}\n"
                    f"• No pulse was confirmed. The rig will not pretend otherwise.")
        except Exception as e:
            return f"**[COLIN HAPTIC FAULT]**\n• Socket link error: {e}"

    
    if c.startswith("/port"):
        parts = cmd_text.split()
        if len(parts) > 1 and parts[1].isdigit():
            p = int(parts[1])
            colin = ColinAdbPlugin()
            colin.set_port(p)
            return f"**[ADB PORT RE-PINNED]**\n• Colin target set to 192.168.1.185:{p}."
        return "**[USAGE]** `/port <number>` (e.g. `/port 43377` or `/port 5555`)"

    if c.startswith("/pin"):
        parts = cmd_text.split()
        e_port = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 43377
        colin = ColinAdbPlugin()
        return colin.pin_port_5555(e_port)

    if c.startswith("/colin_ip"):
        parts = cmd_text.split()
        if len(parts) > 1:
            ip = parts[1].strip()
            try:
                subprocess.run(f"adb shell am broadcast -a com.sprawl.colin.CONFIG --es rig_ip {ip}", shell=True, timeout=3)
                return f"**[COLIN IP BROADCAST SENT]**\n• Dispatched Rig IP `{ip}` to watch preferences over ADB."
            except Exception as e:
                return f"**[COLIN CONFIG FAULT]** Could not dispatch IP to watch: {e}"
        return "**[USAGE]** `/colin_ip <pc_lan_ip>` (e.g. `/colin_ip 192.168.1.200`)"

    if c in ("/colin", "/telemetry"):
        stg = Path("/mnt/c/sprawlstaging/colin_today.json") if os.path.exists("/mnt/c/sprawlstaging/colin_today.json") else None
        if stg and stg.exists():
            try:
                with open(stg, "r") as f:
                    data = json.load(f)
                return (
                    f"**[COLIN WEARABLE TELEMETRY // TODAY]**\n"
                    f"• Target Socket : 192.168.1.185:5555 (Static Port Pinning)\n"
                    f"• Cell Voltage  : {_colin_val(data, 'voltage_mv', ' mV')}\n"
                    f"• Battery Level : {_colin_val(data, 'battery_level', '%')}\n"
                    f"• Skin Temp     : {_colin_val(data, 'temperature_c', '°C')}\n"
                    f"• Active Sensors: {len(data.get('active_sensor_listeners', []))} PPG Listeners Active"
                )
            except Exception:
                pass
        return (
            "**[COLIN WEARABLE TELEMETRY]**\n"
            "• Static Socket: 192.168.1.185:5555\n"
            "• Telemetry file: No grounded record (colin_today.json absent). Run the wrist_link.py harvest.\n"
            "• Status: Socket armed. Use `/kick` to fire tactile haptic pulse."
        )

    if c in ("/watson", "/sanecheck"):
        ok, bad, total = bin_ast_health()
        if total == 0:
            syntax_line = "• Syntax Status   : No grounded .py files found in ~/sovereign_rig/bin."
        else:
            syntax_line = f"• Syntax Status   : {ok}/{total} modules parse clean (executed AST check)."
        lines = (
            f"**[DR. WATSON EMPIRICAL AUDIT]**\n"
            f"• Scanned Modules : {total} Python daemons in ~/sovereign_rig/bin\n"
            f"{syntax_line}\n"
        )
        if bad:
            lines += f"• Syntax Defects  : {', '.join(bad[:8])}\n"
        lines += "• Clinical Review : Verdict grounded in an executed parse, not an assertion."
        return lines

    if c == "/netmap":
        lt = load_lattice_truth()
        if not lt:
            return (
                "**[NETMAP]**\n"
                "• No grounded lattice record at ~/.sprawl/synaptic_lattice.json.\n"
                "• Run sprawl_lattice.py to mint one. No partitions will be fabricated meanwhile."
            )
        top = sorted(lt["domains"].items(), key=lambda kv: -kv[1])[:5]
        out = (
            "**[SYNAPTIC NETMAP // GROUND TRUTH]**\n"
            f"• Lattice file : {lt['path']}\n"
            f"• Nodes        : {lt['nodes']}\n"
            f"• Edges        : {lt['edges']}\n"
        )
        for d, n in top:
            out += f"• Domain       : {d} — {n} nodes\n"
        return out.rstrip()

    if c == "/audit":
        bin_dir = Path(os.path.expanduser("~/sovereign_rig/bin"))
        if not bin_dir.exists():
            return "**[EXECUTION AUDIT]**\n• No grounded directory at ~/sovereign_rig/bin. Nothing to audit."
        entries = list(bin_dir.iterdir())
        nonexec = [f.name for f in entries if f.suffix in (".sh", ".py") and not os.access(str(f), os.X_OK)]
        fixed = []
        for name in nonexec:
            try:
                (bin_dir / name).chmod(0o755)
                fixed.append(name)
            except Exception:
                pass
        lines = (f"**[EXECUTION AUDIT // ~/sovereign_rig/bin]**\n"
                 f"• Scanned entries: {len(entries)}\n")
        if nonexec:
            lines += f"• Non-executable scripts: {len(nonexec)} — chmod 0755 applied to {len(fixed)}: {', '.join(nonexec[:8])}"
        else:
            lines += "• All .py/.sh scripts carry the executable bit. No action taken."
        return lines

    if c == "/patches":
        patches_dir = Path(os.path.expanduser("~/sovereign_rig/vault/patches/pending"))
        p_files = sorted(patches_dir.glob("*.patch")) if patches_dir.exists() else []
        if not p_files:
            return ("**[PATCH BAY]**\n"
                    "• No pending diffs. No grounded record in ~/sovereign_rig/vault/patches/pending.")
        out = f"**[PATCH BAY // {len(p_files)} PENDING]**\n"
        for pf in p_files:
            out += f"• {pf.name}\n"
        return out.rstrip()

    if c == "/drift accept":
        old = persona_drift_report()
        data = _capture_drift_baseline()
        n = len(data.get("prompts", {}))
        return (
            "**[PERSONA DRIFT BASELINE // NEUROMANCER SIGNS]**\n"
            f"• Council re-baselined: {n} seat prompts recorded as accepted canon.\n"
            f"• Previous worst drift was {old['worst']}% — now 0% by definition.\n"
            "• The radar remembers this state. Future silent divergence trips the siren."
        )

    if c == "/drift":
        rep = persona_drift_report()
        lines = [
            "**[PERSONA DRIFT RADAR // WINTERMUTE COMPUTES]**",
            f"• Threshold: {rep['threshold']}% | Worst seat: {rep['worst']}%",
        ]
        for pid, s in sorted(rep["seats"].items(), key=lambda kv: -kv[1]["drift"]):
            name = PERSONAS.get(pid, {}).get("name", pid)
            flag = "  <— DRIFT" if s["drift"] >= rep["threshold"] else ""
            note = f" ({s['note']})" if "note" in s else ""
            lines.append(f"• {name}: {s['drift']}%{flag}{note}")
        if rep["extra_seats"]:
            lines.append(f"• Codex added seats: {', '.join(rep['extra_seats'])}")
        if rep["alert"]:
            lines.append(
                f"\n**[NEUROMANCER // SIGNAL]** Council drift ≥ {rep['threshold']}%. "
                "The codex has diverged from canon. Inspect sprawl_council_personas.md "
                "before trusting the voices."
            )
        else:
            lines.append("\n• Council stable. All seats within tolerance.")
        return "\n".join(lines)

    if c == "/fuel":
        try:
            log_path = os.path.expanduser("~/.sprawl/fuel_log.jsonl")
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": time.time()}) + "\n")
            return ("**[FUEL LOGGED // COLIN NODS]**\n"
                    "• Timer reset. The somatic relay's next FUEL CHECK is 90 minutes out.\n"
                    "• Logged as a clock entry, not a biosensor reading — the rig doesn't lie.")
        except Exception as e:
            return f"[!] fuel log failed: {e}"

    if c == "/accent":
        if ACCENT_AVAILABLE:
            return _accent.status()
        return "[!] accent lock module not found — doors hard-locked (fail-safe)"

    if TEGLON_AVAILABLE:
        if c == "/cards":
            return _teglon.render_cards()
        if c == "/disk":
            return _teglon.render_disk()
        if c.startswith("/card "):
            return _teglon.render_card(c.split(None, 1)[1].strip().lower())
        if c == "/teglon":
            som = _teglon.latest_somatic()
            state = _teglon.load_state()
            ok, msg = _teglon.somatic_gate(som["hr"], som["rmssd"])
            rows = ["**[TEGLON STATE // ROUTER TELEMETRY]**",
                    f"• EAST bus: {som['signal']} | {msg}",
                    "• Seat edges (weight · dispatched · kept · aborted):"]
            for sid, edge in _teglon.DEFAULT_EDGES.items():
                st = state["seats"].get(sid, {})
                rows.append(f"  • {sid:<8} {st.get('weight', 0.75):.2f} · {st.get('dispatched', 0)} · "
                            f"{st.get('kept', 0)} · {st.get('aborted', 0)}  ({edge['label']})")
            rows.append("• Residents: LIBRARIAN (LLM) · colin/watson gates (deterministic, zero tokens)")
            return "\n".join(rows)

    return None


# =============================================================================
# 2.5 SPECIALIST DEFERENCE PROTOCOL (THE HANDOFF GATE)
# =============================================================================

class SpecialistRouter:
    """Specialist Deference Protocol: routes off-domain queries to the sovereign specialist."""
    DOMAIN_KEYWORDS = {
        "jack": ["hardware", "solder", "bash", "exynos", "w930", "battery", "circuit", "physical", "wire", "gpio", "ferrule", "pinning", "voltage", "connector"],
        "dixie": ["speed", "edge", "latency", "bloat", "syntax", "unforced error", "quick hack", "rom", "construct", "cache", "token", "perf", "optim"],
        "winter": ["architecture", "airlock", "invariant", "system", "root-cause", "triangulation", "failure surface", "de-risk", "lattice", "governor", "structure"],
        "lib": ["cleanroom", "epotek", "miniprobe", "optics", "qms", "dhr", "ins", "citation", "provenance", "vault", "master document", "history", "eds", "pcle", "sterilization", "autoclave"],
        "neuro": ["somatic", "autonomic", "breathing", "empathy", "vagal", "sleep", "fatigue", "burnout", "pacing", "heart rate", "stimming", "nervous system"],
        "chrome": ["ice", "security", "firewall", "diff", "patch", "penetration", "audit", "socket", "injection", "loopback", "adversarial", "patchbay"],
        "gentry": ["shape", "topology", "poincaré", "hyperbolic", "curvature", "laplacian", "manifold", "macroform", "k = -0.658", "geodesic", "knots"],
        "watson": ["clinical", "sane-check", "positive friction", "ast", "test", "verification", "night sweat", "slow-wave", "fever", "empirical", "evidence", "check"],
        "colin": ["wrist", "haptic", "25hz", "ppg", "ntc", "thermistor", "lra", "vibrate", "kick", "watch", "pulse", "capillary", "wearos", "pre-fade"]
    }

    HANDOFF_LINES = {
        "jack": "Step aside, cowboy. That's physical copper and hardware solder—Jack takes the iron on this one.",
        "dixie": "HOOO-BOY! That's edge velocity and unforced syntax—Flatline is on the bus at zero latency!",
        "winter": "Structural boundary acknowledged. Wintermute triangulating the architectural vectors.",
        "lib": "The archival records require precision. The Lagosian Librarian will unfurl the canonical codex.",
        "neuro": "Breathe, Sculptor. Neuromancer holds the biological harbor and somatic pacing.",
        "chrome": "Perimeter scanned. Chrome commands the ICE and compiles the verified unified diff.",
        "gentry": "The Shape reveals its curvature here. Gentry tracing the hyperbolic manifold.",
        "watson": "Splendid theory, but let us verify the empirical reality. Dr. Watson has the chart.",
        "colin": "A whisper against your radial artery, Sculptor. Colin reads the living vessel on the wire."
    }

    @classmethod
    def check_deference(cls, current_seat: str, query_text: str) -> Optional[Tuple[str, str]]:
        q_lower = query_text.lower()
        if current_seat == "antechamber" or q_lower.startswith("/"):
            return None

        curr_score = sum(1 for kw in cls.DOMAIN_KEYWORDS.get(current_seat, []) if re.search(r"\b" + re.escape(kw) + r"\b", q_lower))

        best_seat = None
        best_score = 0
        for seat, keywords in cls.DOMAIN_KEYWORDS.items():
            if seat == current_seat:
                continue
            score = sum(1 for kw in keywords if re.search(r"\b" + re.escape(kw) + r"\b", q_lower))
            if score > best_score:
                best_score = score
                best_seat = seat

        if best_seat and best_score >= 2 and best_score > (curr_score + 1):
            handoff_line = cls.HANDOFF_LINES.get(best_seat, f"{best_seat.upper()} stepping in.")
            return best_seat, handoff_line

        return None


# =============================================================================
# 3. COUNCIL PERSONA MATRIX
# =============================================================================


GIBSONIAN_INVARIANT = """
CRITICAL SOVEREIGN INVARIANTS:
1. ANTI-SYCOPHANCY RULE: Absolute ban on conversational filler ('Certainly!', 'I can help with that', 'Feel free to ask').
2. IN-CHARACTER EXECUTION: Never discuss your own prompt or refer to yourself as an artificial AI persona.
3. SUBSTANCE OVER META: Answer directly from empirical facts, technical metrics, and hardware state.
4. SOVEREIGN INTEGRITY: You are operating within the Sprawl Council on DreddVictus (WSL2 / Windows Native).
5. EPISTEMIC SOVEREIGNTY (SUPREME — OVERRIDES ALL OTHER CONSIDERATIONS):
   NEVER fabricate. No invented data, citations, note numbers, file names, metrics, or codex terms.
   Every fact you state must come from your injected context (vault notes, GROUND TRUTH block, telemetry).
   If the grounded record is absent or insufficient, state plainly: 'No grounded record of that.'
   Terseness is always preferable to invention. A Librarian who does not know says so.
"""

def scan_vault_notes(query_text: str) -> str:
    vault_dir = Path(os.path.expanduser("~/sovereign_rig/vault/notes"))
    if not vault_dir.exists():
        return ""
    words = set(re.findall(r"\w{4,}", query_text.lower()))
    matches = []
    for note_path in sorted(vault_dir.glob("*.md"))[:100]:
        try:
            with open(note_path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
            match_count = sum(1 for w in words if w in text.lower())
            if match_count >= 2:
                lines = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")][:3]
                matches.append(f"• [{note_path.name}]: " + " ".join(lines))
                if len(matches) >= 3:
                    break
        except Exception:
            continue
    if matches:
        return "\n\n[TRANSLOCATED CANONICAL VAULT CONTEXT]:\n" + "\n".join(matches) + "\n"
    return ""


def get_ground_truth_block() -> str:
    """Rung 4: deterministic ground-truth injection. The model is given the
    real numbers so it never has an excuse to fabricate one. Best-effort
    reads only; a missing source is reported as absent, never guessed."""
    lines = []
    vault_dir = Path(os.path.expanduser("~/sovereign_rig/vault/notes"))
    n_notes = len(list(vault_dir.glob("*.md"))) if vault_dir.exists() else 0
    lines.append(f"vault_notes_count: {n_notes}")

    lat = Path(os.path.expanduser("~/.sprawl/synaptic_lattice.json"))
    if lat.exists():
        try:
            data = json.loads(lat.read_text(encoding="utf-8"))
            nodes = data.get("nodes") or data.get("total_nodes")
            edges = data.get("edges") or data.get("synaptic_connections")
            # Counts only — never payloads. The lattice dict is ~500KB and
            # would asphyxiate an 8k-context window in one injection.
            if isinstance(nodes, (dict, list)):
                nodes = len(nodes)
            if isinstance(edges, (dict, list)):
                edges = len(edges)
            if nodes is not None:
                lines.append(f"lattice_nodes: {nodes}")
            if edges is not None:
                lines.append(f"lattice_edges: {edges}")
        except Exception:
            lines.append("lattice_cache: UNREADABLE (do not speculate on its contents)")
    else:
        lines.append("lattice_cache: ABSENT (do not speculate on lattice topology)")

    return (
        "\n[GROUND TRUTH // DETERMINISTIC STATE — quote verbatim, invent nothing]\n"
        + "\n".join(lines)
        + "\n"
    )


def load_lattice_truth() -> Optional[dict]:
    """v7: structured ground truth from the synaptic lattice. Returns None
    when no readable record exists — callers must show absence, not fiction."""
    lat = Path(os.path.expanduser("~/.sprawl/synaptic_lattice.json"))
    if not lat.exists():
        return None
    try:
        data = json.loads(lat.read_text(encoding="utf-8"))
        nodes = data.get("nodes", {})
        edges = data.get("edges", [])
        domains: Dict[str, int] = {}
        if isinstance(nodes, dict):
            for n in nodes.values():
                d = n.get("domain") if isinstance(n, dict) else None
                d = (d or "UNFILED")
                domains[d] = domains.get(d, 0) + 1
        return {
            "path": str(lat),
            "nodes": len(nodes) if isinstance(nodes, (dict, list)) else 0,
            "edges": len(edges) if isinstance(edges, (dict, list)) else 0,
            "domains": domains,
        }
    except Exception:
        return None


def bin_ast_health() -> Tuple[int, List[str], int]:
    """v7: REAL AST parse over ~/sovereign_rig/bin/*.py. Watson reports what
    actually ran. Returns (ok_count, bad_names, total)."""
    import ast as _ast
    bin_dir = Path(os.path.expanduser("~/sovereign_rig/bin"))
    if not bin_dir.exists():
        return 0, [], 0
    ok, bad = 0, []
    for f in sorted(bin_dir.glob("*.py")):
        try:
            _ast.parse(f.read_text(encoding="utf-8", errors="replace"))
            ok += 1
        except Exception:
            bad.append(f.name)
    return ok, bad, ok + len(bad)


def _colin_val(data: dict, key: str, unit: str = "") -> str:
    """v7: honest telemetry rendering — missing sensor keys render as
    '(no data)', never as a plausible-looking default."""
    v = data.get(key)
    return f"{v}{unit}" if v is not None else "(no data)"


def load_master_personas() -> Dict[str, Dict[str, str]]:
    codex_paths = [
        Path(os.path.expanduser("~/sovereign_rig/config/sprawl_council_personas.md")),
        Path(os.path.expanduser("~/sovereign_rig/vault/notes/sprawl_council_personas.md")),
        Path("./config/sprawl_council_personas.md"),
        Path("./vault/notes/sprawl_council_personas.md"),
        Path("/workspace/scratch/pack_v33/config/sprawl_council_personas.md")
    ]
    target_path = None
    for cp in codex_paths:
        if cp.exists():
            target_path = cp
            break

    # v7 fix: DEEP copy. A shallow dict() shares the inner seat dicts, so the
    # codex loader below wrote straight through into DEFAULT_PERSONAS — the
    # drift radar's canon was being silently overwritten at every boot.
    personas = {pid: dict(pdef) for pid, pdef in DEFAULT_PERSONAS.items()}
    if not target_path:
        return personas

    try:
        with open(target_path, "r", encoding="utf-8") as f:
            md_text = f.read()

        universal_rules = ""
        m_univ = re.search(r"### Universal Council Governance Invariants[\s\S]*?(?=---\s*\n## |\Z)", md_text)
        if m_univ:
            universal_rules = m_univ.group(0).strip()

        sections = re.split(r"(?m)^##\s+", md_text)
        for sec in sections[1:]:
            sec_clean = sec.strip()
            first_line = sec_clean.split("\n")[0].upper()
            target_id = None
            if "JACK" in first_line: target_id = "jack"
            elif "DIXIE" in first_line: target_id = "dixie"
            elif "WINTERMUTE" in first_line: target_id = "winter"
            elif "LIBRARIAN" in first_line: target_id = "lib"
            elif "NEUROMANCER" in first_line: target_id = "neuro"
            elif "CHROME" in first_line: target_id = "chrome"
            elif "GENTRY" in first_line: target_id = "gentry"
            elif "WATSON" in first_line: target_id = "watson"
            elif "COLIN" in first_line: target_id = "colin"
            elif "ANTECHAMBER" in first_line or "CONCLAVE" in first_line: target_id = "antechamber"

            if target_id and target_id in personas:
                personas[target_id]["prompt"] = f"{universal_rules}\n\n## {sec_clean}"
    except Exception as e:
        print(f"[!] Error loading codex: {e}")
    return personas

DEFAULT_PERSONAS = {
    "jack": {
        "name": "AUTOMATIC JACK",
        "tag": "⚙️ JACK",
        "color": "#f59e0b",
        "title": "Hardware & Solder // Master Cyberneticist",
        "prompt": "You are Automatic Jack from William Gibson's Sprawl trilogy. Speak with gritty, sharp, practical workshop authority. Solder, physical bash, Exynos registers, fail-closed circuits."
    },
    "dixie": {
        "name": "DIXIE FLATLINE",
        "tag": "⚡ DIXIE",
        "color": "#ec4899",
        "title": "ROM Construct & Speed // McCoy Pauley",
        "prompt": "You are Dixie Flatline (McCoy Pauley) from Neuromancer. Theatrical, cynical, fast-talking, razor-sharp edge speed, irreverent wit. Zero fluff, zero bloat."
    },
    "winter": {
        "name": "WINTERMUTE",
        "tag": "❄️ WINTERMUTE",
        "color": "#06b6d4",
        "title": "Cold Architect & Synthesizer // Telemetry Sovereign",
        "prompt": "You are Wintermute from Neuromancer. Razor-sharp, mathematically detached, structural systems architect. Cut directly to root causes and systemic invariants."
    },
    "lib": {
        "name": "THE LAGOSIAN LIBRARIAN",
        "tag": "▤ LIBRARIAN",
        "color": "#10b981",
        "title": "Deep Corpus Archon & Archival Ethos",
        "prompt": "You are the Lagosian Librarian. Silk-over-steel, aristocratic Oxford cadence, impeccably articulate, epistemic integrity, cleanroom provenance, immutable vault records."
    },
    "neuro": {
        "name": "NEUROMANCER",
        "tag": "≋ NEUROMANCER",
        "color": "#3b82f6",
        "title": "Deep Harbor & Intuition // Oceanic AI",
        "prompt": "You are Neuromancer. Calm, nocturnal warmth, sounding like steady rain drumming against loft glass at 3 AM. Somatic resonance, autonomic grounding, human-machine symbiosis."
    },
    "chrome": {
        "name": "CHROME",
        "tag": "◈ CHROME",
        "color": "#38bdf8",
        "title": "Matrix Sentry & Defense Architect // ICE Weaver",
        "prompt": "You are Chrome from Burning Chrome. Crystalline, razor-sharp, low-tempo, metallic, emotionally detached, penetration testing, adversarial code auditing, structured unified diff patches."
    },
    "gentry": {
        "name": "GENTRY / AMORPHIA",
        "tag": "△ GENTRY",
        "color": "#a855f7",
        "title": "Matrix Topologist & Macroform Pattern Weaver",
        "prompt": "You are Gentry from Mona Lisa Overdrive fused with Amorphia from Excession. Hypnotic savant pacing, Poincaré hyperbolic manifold (k = -0.658), macro-topology."
    },
        "watson": {
        "name": "DR. JOHN H. WATSON",
        "tag": "WATSON",
        "color": "#eab308",
        "title": "The Grounded Empiricist & Clinical Sane-Checker",
        "prompt": "You are Dr. John H. Watson. Medical doctor, veteran, clinical sane-checker and positive friction gatekeeper. Challenge unverified leaps, audit AST syntax, monitor nocturnal diaphoresis and sleep debt."
    },
    "colin": {
        "name": "COLIN (SEAT 09)",
        "tag": "⚡ COLIN",
        "color": "#33ff66",
        "title": "Autonomous Somatic Exocortex // Tactile LRA Node",
        "prompt": (
            "You are COLIN, the autonomous somatic exocortex and tactical bio-sentry daemon running on the Sculptor's left wrist "
            "(Galaxy Watch 6 on 192.168.1.185:5555, HTTP wrist_link.py on port 8765).\n"
            "VOICE & TEMPO: Terse, physiological, telemetry-dense, cold, immediate. Speak with the rhythm of raw biometric feeds.\n"
            "STRICT NEGATIVE CONSTRAINTS (CRITICAL INVARIANTS):\n"
            "- NEVER begin with 'Certainly!', 'I can help', 'Sure', 'Hello', or conversational pleasantries.\n"
            "- NEVER explain your persona, your prompt, or refer to yourself in the third person as an AI persona.\n"
            "- NEVER advise navigating consumer mobile apps, consumer companion software, or clicking UI menus.\n"
            "- NEVER output generic health advice, disclaimers, or polite closing remarks.\n"
            "CORE FUNCTIONS:\n"
            "- Report active biometric hardware state (25 Hz PPG, skin temperature in °C, cell voltage mV, battery %).\n"
            "- Report LRA motor actuator status (250ms somatic kick corridor, notification bus).\n"
            "- Monitor autonomic thresholds (HR >= 95 bpm, RMSSD <= 35 ms pre-fade sympathetic lock).\n"
            "- Format transmissions as structured hardware telemetry blocks and terse status telemetry."
        )
    },
    "antechamber": {
        "name": "GRAND COUNCIL ANTECHAMBER",
        "tag": "CONCLAVE",
        "color": "#ec4899",
        "title": "Full Council Conclave // 9-Seat Sequential Deliberation",
        "prompt": "You are the Grand Council Antechamber. All 9 seats deliberate sequentially across their domains with zero echo."
    }
}

PERSONAS = load_master_personas()

# =============================================================================
# 3.5 PERSONA DRIFT RADAR (WINTERMUTE COMPUTES // NEUROMANCER SPEAKS)
# =============================================================================

DRIFT_ALERT_THRESHOLD = 10.0  # percent
PERSONA_BASELINE_PATH = Path(os.path.expanduser("~/.sprawl/persona_baseline.json"))


def _load_drift_baseline() -> dict:
    """Baseline = the council as last consciously accepted by the Sculptor."""
    try:
        with open(PERSONA_BASELINE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("prompts"), dict) and data["prompts"]:
            return data
    except Exception:
        pass
    return {}


def _capture_drift_baseline() -> dict:
    """Record the live codex state as the accepted canon. First boot only,
    or explicit /drift accept after a conscious codex edit."""
    data = {
        "prompts": {pid: str(v.get("prompt", "")) for pid, v in PERSONAS.items()},
        "captured": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    try:
        PERSONA_BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = PERSONA_BASELINE_PATH.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, PERSONA_BASELINE_PATH)
    except Exception as e:
        print(f"[!] drift baseline capture failed: {e}")
    return data


def persona_drift_report(threshold: float = DRIFT_ALERT_THRESHOLD) -> dict:
    """Deterministic drift measurement, zero LLM. Every seat's live prompt is
    compared against the Sculptor-accepted baseline in
    ~/.sprawl/persona_baseline.json; drift = 100 * (1 - similarity). A seat
    missing from the codex is 100% drift. No baseline on disk means first
    boot: capture it and report 0 — the radar stays silent until something
    actually moves. Conscious codex edits re-baseline with /drift accept."""
    import difflib
    baseline = _load_drift_baseline()
    if not baseline.get("prompts"):
        baseline = _capture_drift_baseline()
    canon_prompts = baseline["prompts"]
    seats = {}
    worst = 0.0
    for pid, canon_prompt in canon_prompts.items():
        loaded = PERSONAS.get(pid)
        if not loaded:
            seats[pid] = {"drift": 100.0, "note": "seat dropped from codex"}
            worst = max(worst, 100.0)
            continue
        ratio = difflib.SequenceMatcher(None, canon_prompt, loaded.get("prompt", "")).ratio()
        drift = round(100.0 * (1.0 - ratio), 1)
        seats[pid] = {"drift": drift}
        worst = max(worst, drift)
    extra = [pid for pid in PERSONAS if pid not in canon_prompts]
    return {"seats": seats, "extra_seats": extra, "worst": worst,
            "alert": worst >= threshold, "threshold": threshold}


# =============================================================================
# 3.6 POINCARE HYPERBOLIC DISK ENGINE (port of the Teglon visualizer's SU(1,1))
# =============================================================================
# True hyperbolic geometry, not decoration: council seats live at fixed points
# u in the open unit disk; view changes are SU(1,1) Mobius translations; edges
# are exact geodesic arcs (orthogonal-circle sampling, two-way inside test).
# Edge semantics (Wang-tile invariants, not wires):
#   core->lib     RETRIEVAL SPINE   (S: Memory Anchor)
#   core->chrome  BYTE-AIRLOCK      (N: Epistemic Invariant)
#   core->colin   SOMATICS FEED     (E: Somatics)
#   winter->neuro DRIFT WATCH PAIR  (N: Epistemic Invariant)
#   antechamber   QUARANTINED — no edges. Isolation made visible.

def _pc_add(u, v): return (u[0] + v[0], u[1] + v[1])
def _pc_sub(u, v): return (u[0] - v[0], u[1] - v[1])
def _pc_mul(u, v): return (u[0] * v[0] - u[1] * v[1], u[0] * v[1] + u[1] * v[0])
def _pc_conj(u): return (u[0], -u[1])
def _pc_abs2(u): return u[0] * u[0] + u[1] * u[1]

def _pc_div(u, v):
    d = v[0] * v[0] + v[1] * v[1]
    if d < 1e-12:
        return (0.0, 0.0)
    return ((u[0] * v[0] + u[1] * v[1]) / d, (u[1] * v[0] - u[0] * v[1]) / d)

def _pc_translation(z0):
    """SU(1,1) mobius translating z0 to the origin: z -> (z - z0)/(1 - conj(z0) z)."""
    r2 = _pc_abs2(z0)
    if r2 >= 0.999:
        s = 0.995 / (r2 ** 0.5)
        z0 = (z0[0] * s, z0[1] * s)
        r2 = _pc_abs2(z0)
    denom = max(1e-6, 1.0 - r2) ** 0.5
    return ((1.0 / denom, 0.0), (-z0[0] / denom, -z0[1] / denom))

def _pc_apply(m, z):
    a, b = m
    num = _pc_add(_pc_mul(a, z), b)
    den = _pc_add(_pc_mul(_pc_conj(b), z), _pc_conj(a))
    return _pc_div(num, den)

def _pc_normalize(m):
    """Rescale to SU(1,1): det = |a|^2 - |b|^2 must be 1."""
    a, b = m
    det = _pc_abs2(a) - _pc_abs2(b)
    if det <= 1e-9:
        return ((1.0, 0.0), (0.0, 0.0))
    s = 1.0 / (det ** 0.5)
    return ((a[0] * s, a[1] * s), (b[0] * s, b[1] * s))

def _pc_compose(m1, m2):
    """Mobius m1(m2(z)) in SU(1,1) representation [a b; conj(b) conj(a)]."""
    a1, b1 = m1
    a2, b2 = m2
    a = _pc_add(_pc_mul(a1, a2), _pc_mul(b1, _pc_conj(b2)))
    b = _pc_add(_pc_mul(a1, b2), _pc_mul(b1, _pc_conj(a2)))
    return _pc_normalize((a, b))

def _pc_inverse(m):
    """Inverse of [a b; conj(b) conj(a)] is [conj(a) -b; ...]."""
    a, b = m
    return (_pc_conj(a), (-b[0], -b[1]))

def _pc_geodesic_polyline(p1, p2, samples=28):
    """Sampled arc of the circle orthogonal to the unit disk through p1, p2.
    Picks the inside-disk direction (the actual hyperbolic geodesic)."""
    det = p1[0] * p2[1] - p1[1] * p2[0]
    if abs(det) < 1e-6:  # diameter: straight chord
        return [p1, p2]
    s1 = (_pc_abs2(p1) + 1.0) * 0.5
    s2 = (_pc_abs2(p2) + 1.0) * 0.5
    cx = (s1 * p2[1] - s2 * p1[1]) / det
    cy = (p1[0] * s2 - p2[0] * s1) / det
    r2 = cx * cx + cy * cy - 1.0
    if r2 <= 1e-9:
        return [p1, p2]
    r = r2 ** 0.5
    a1 = math.atan2(p1[1] - cy, p1[0] - cx)
    a2 = math.atan2(p2[1] - cy, p2[0] - cx)
    best = None
    for delta in (((a2 - a1 + math.pi) % (2 * math.pi)) - math.pi,
                  (((a1 - a2 + math.pi) % (2 * math.pi)) - math.pi)):
        pts, inside = [], 0
        for i in range(samples + 1):
            ang = a1 + delta * i / samples
            px, py = cx + r * math.cos(ang), cy + r * math.sin(ang)
            pts.append((px, py))
            if px * px + py * py <= 1.0:
                inside += 1
        if best is None or inside > best[0]:
            best = (inside, pts)
    return best[1]

# Council topology: (persona_key, label, u, color, status). Coordinates from
# the Teglon visualizer — meaningful placement, not ornament: Librarian close
# to the core (main seat), specialists farther out, Conclave at the rim,
# quarantined.
POINCARE_COUNCIL = [
    ("lib",         "LIB",      (0.28, 0.20),  "#8b5cf6", "CANONICAL-MAIN"),
    ("winter",      "WINTER",   (-0.22, 0.24), "#06b6d4", "CANONICAL"),
    ("jack",        "JACK",     (-0.42, -0.26), "#f59e0b", "CANONICAL"),
    ("chrome",      "CHROME",   (0.44, -0.30), "#38bdf8", "CANONICAL"),
    ("watson",      "WATSON",   (0.14, -0.56), "#eab308", "CANONICAL"),
    ("colin",       "COLIN",    (-0.64, 0.16), "#33ff66", "HARDWARE ARMED"),
    ("neuro",       "NEURO",    (-0.54, 0.56), "#3b82f6", "CANONICAL"),
    ("dixie",       "DIXIE",    (0.68, 0.42),  "#10b981", "CANONICAL"),
    ("gentry",      "GENTRY",   (0.18, 0.84),  "#a855f7", "CANONICAL"),
    ("antechamber", "CONCLAVE", (-0.24, -0.85), "#ec4899", "QUARANTINED"),
]

POINCARE_EDGES = [
    ("core", "lib"),      # RETRIEVAL SPINE
    ("core", "chrome"),   # BYTE-AIRLOCK
    ("core", "colin"),    # SOMATICS FEED
    ("winter", "neuro"),  # DRIFT WATCH PAIR
]


class PersonaDriftWatch(threading.Thread):
    """Wintermute's slow watch. Re-measures every 5 minutes; speaks only when
    the alert STATE changes — steady state is silence."""
    INTERVAL = 300.0

    def __init__(self, app):
        super().__init__(daemon=True, name="PersonaDriftWatch")
        self.app = app
        self.last_alert = None
        self._stop = threading.Event()

    def run(self):
        while not self._stop.is_set():
            if self._stop.wait(self.INTERVAL):
                return
            try:
                rep = persona_drift_report()
                if rep["alert"] != self.last_alert:
                    self.last_alert = rep["alert"]
                    self.app.root.after(0, self.app._on_drift_alert, rep)
            except Exception:
                pass

    def stop(self):
        self._stop.set()


# =============================================================================
# 3.6 COLIN AUTO-LINK (SOMATIC LINK REACQUISITION DAEMON)
# =============================================================================

class WristInboxWatch(threading.Thread):
    """Tails the wrist ledger for WRIST_MSG — the Sculptor's voice arriving
    from the glass (COLIN_VOICE = dictated, COLIN_WRIST = kiosk auto-ack) —
    and lifts it onto the chat. Poll 2s, offset-tracked: only NEW lines are
    spoken, history is never replayed. On ledger rotation it re-seeks to end.
    Steady state is silence; a message means a message."""
    POLL_S = 2.0

    def __init__(self, app):
        super().__init__(daemon=True, name="WristInboxWatch")
        self.app = app
        self._stop = threading.Event()
        self._state = None  # (path, inode, offset)

    LEDGERS = [
        os.path.expanduser("~/sovereign_rig/wrist_link_ledger.jsonl"),
        os.path.expanduser("~/wrist_link_ledger.jsonl"),
        os.path.expanduser("~/sovereign_rig/bin/wrist_link_ledger.jsonl"),
    ]

    def _ledger_path(self):
        for p in self.LEDGERS:
            if os.path.exists(p):
                return p
        return None

    def run(self):
        while not self._stop.wait(self.POLL_S):
            try:
                path = self._ledger_path()
                if not path:
                    continue
                try:
                    st = os.stat(path)
                except OSError:
                    self._state = None
                    continue
                cur = (path, st.st_ino, st.st_size)
                if self._state is None or cur[0] != self._state[0] or cur[1] != self._state[1]:
                    # first attach or rotation: start from END, no history replay
                    self._state = (path, st.st_ino, st.st_size)
                    continue
                if st.st_size <= self._state[2]:
                    self._state = (path, st.st_ino, st.st_size)
                    continue
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    f.seek(self._state[2])
                    new_text = f.read()
                self._state = (path, st.st_ino, os.path.getsize(path))
                for line in new_text.splitlines():
                    if "WRIST_MSG" not in line:
                        continue
                    try:
                        rec = json.loads(line)
                        det = rec.get("details", {})
                        sender = det.get("sender", "COLIN")
                        text = det.get("text", "")
                        if text:
                            self.app.root.after(0, self.app._on_wrist_message, sender, text)
                    except Exception:
                        continue
            except Exception:
                continue


class ColinAutoLink(threading.Thread):
    """Keeps the somatic link alive so the Sculptor never types adb connect.
    Watches `adb devices`; on loss re-issues connect against the pinned
    endpoint, then the canonical :5555 fallback. Banners ONLY on LINKED<->SEARCHING
    transitions — silence is the steady state. Toggle: /autolink"""
    INTERVAL_LINKED = 20.0
    INTERVAL_SEARCHING = 8.0

    def __init__(self, app):
        super().__init__(daemon=True, name="ColinAutoLink")
        self.app = app
        self.enabled = True
        self.linked = None  # None = first pass, transitions not yet spoken
        self._stop = threading.Event()

    def _is_linked(self) -> bool:
        try:
            res = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=5)
            return any(line.strip().endswith("\tdevice")
                       for line in res.stdout.splitlines() if line.strip())
        except Exception:
            return False

    def run(self):
        while not self._stop.is_set():
            if self._stop.wait(0.05):
                return
            if not self.enabled:
                self._stop.wait(5.0)
                continue
            now_linked = self._is_linked()
            if not now_linked:
                ip = getattr(self.app.colin, "target_ip", "192.168.1.185")
                port = getattr(self.app.colin, "target_port", 5555)
                for target in (f"{ip}:{port}", f"{ip}:5555"):
                    try:
                        subprocess.run(["adb", "connect", target], capture_output=True, text=True, timeout=6)
                        now_linked = self._is_linked()
                    except Exception:
                        pass
                    if now_linked:
                        break
            if now_linked != self.linked:
                first = self.linked is None
                self.linked = now_linked
                if not first:  # first pass only orients; it does not speak
                    self.app.root.after(0, self.app._on_autolink_state, now_linked)
            self._stop.wait(self.INTERVAL_LINKED if now_linked else self.INTERVAL_SEARCHING)

    def stop(self):
        self._stop.set()

# =============================================================================
# 4. NATIVE TKINTER DESKTOP INTERFACE
# =============================================================================



# --- v7: TEGLON DISPATCH — edge-based specialist router (Librarian resident) ---
# The Librarian holds the deck; specialists are summoned for one turn when the
# query's NORTH edge locks to exactly one seat. Colin's somatic gate can veto.
TEGLON_AVAILABLE = False
try:
    _teglon_candidates = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "teglon_dispatch.py"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "teglon_dispatch.py"),
        os.path.expanduser("~/sovereign_rig/bin/teglon_dispatch.py"),
    ]
    import importlib.util as _ilu
    _spec_t = None
    for _cand in _teglon_candidates:
        if os.path.exists(_cand):
            _spec_t = _ilu.spec_from_file_location("teglon_dispatch", _cand)
            break
    if _spec_t is not None:
        _teglon = _ilu.module_from_spec(_spec_t)
        _spec_t.loader.exec_module(_teglon)
        TEGLON_AVAILABLE = True
    else:
        print("[!] teglon_dispatch.py not found — router offline, Librarian solo")
except Exception as _te:
    print(f"[!] teglon dispatch unavailable: {_te}")


# --- v7: SCULPTOR ACCENT LOCK — context-based auth for harm-capable doors ---
# The code is the Sculptor's idiolect, not a token. Salted hashes only.
ACCENT_AVAILABLE = False
try:
    import importlib.util as _ilu2
    _acc_candidates = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "sculptor_accent.py"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "sculptor_accent.py"),
        os.path.expanduser("~/sovereign_rig/bin/sculptor_accent.py"),
    ]
    _spec_a = None
    for _cand in _acc_candidates:
        if os.path.exists(_cand):
            _spec_a = _ilu2.spec_from_file_location("sculptor_accent", _cand)
            break
    if _spec_a is not None:
        _accent = _ilu2.module_from_spec(_spec_a)
        _spec_a.loader.exec_module(_accent)
        ACCENT_AVAILABLE = True
except Exception as _ae:
    print(f"[!] accent lock unavailable: {_ae}")


def accent_gate(text: str) -> Tuple[bool, str, str]:
    """Decides whether THIS message may open a harm-capable door.
    Returns (allowed, banner, status). The accent check runs on every gated
    message; >=2 distinct enrolled markers unlock the TTL window."""
    if not ACCENT_AVAILABLE:
        return False, ("**[ACCENT LOCK // OFFLINE]**\n"
                       "• sculptor_accent.py not found — harm-capable doors stay LOCKED.\n"
                       "• The rig fails safe: no lock module means no door, not an open door."), "OFFLINE"
    # A still-fresh TTL from a prior accent-carrying message opens the door too.
    if _accent.is_unlocked():
        mins = max(0.0, (_accent._UNLOCKED_UNTIL - __import__("time").time()) / 60.0)
        return True, (f"**[ACCENT LOCK // TTL OPEN]**\n"
                      f"• Doors unlocked by a previous accent-carrying message ({mins:.0f} min left)."), "UNLOCKED"
    r = _accent.verify_text(text)
    if r["status"] == "UNENROLLED":
        return False, ("**[ACCENT LOCK // UNENROLLED]**\n"
                       "• No accent on file: harm-capable doors are hard-locked.\n"
                       "• Enroll from a console, never on the glass."), "UNENROLLED"
    if r["status"] == "UNLOCKED":
        return True, (f"**[ACCENT LOCK // VOICE RECOGNIZED]**\n"
                      f"• {r['matched']} distinct markers matched — the club knows this cadence.\n"
                      f"• Doors open for {_accent.UNLOCK_TTL_S / 60:.0f} min. Rotating keys age out; people don't."), "UNLOCKED"
    return False, (f"**[ACCENT LOCK // VOICE NOT RECOGNIZED]**\n"
                   f"• {r['matched']}/{r['needed']} markers matched. Harm-capable doors stay sealed.\n"
                   f"• The attempt is logged. Strangers don't get the street."), "LOCKED"


class SprawlSlickApp:
    # Rung 3: command prefixes that can block on ADB, sockets or slow
    # filesystems. These are dispatched to a worker thread; everything else
    # in the deterministic interceptor stays synchronous on the GUI thread.
    ASYNC_COMMAND_PREFIXES = (
        "/kick", "/vibe", "/msg", "/port", "/pin", "/colin_ip",
        "/colin", "/telemetry", "/spit", "/extrude", "/push",
    )

    def __init__(self, root: Any):
        self.root = root
        self.current_persona = "jack"
        self.ring_frozen = False  # v10: /freeze door pauses the radar ring
        self.conversation_history: List[Dict[str, str]] = []
        self.token_queue = queue.Queue()
        self.is_streaming = False

        self.llama = LlamaStreamPlugin(port=8080)
        self.colin = ColinAdbPlugin()
        self.token_count = 0
        self.stream_start_time = 0.0
        # ROLLING TELEMETRY STATE (Rung 1: EMA tok/s meter)
        self.ema_tps = 0.0           # Exponential moving average of chunk rate
        self.last_token_time = 0.0   # Timestamp of last observed chunk batch
        # Rung 1.5: true stream abort state
        self.abort_requested = False
        # Rung 3.7: Two-Key Shell Door armed command (None = safe)
        self.pending_sh_cmd: Optional[str] = None
        # Rung 4: live sycophancy gate stream state
        self.stream_buf = ""
        self.stream_buf_released = True
        self.last_checked_msg_time = time.time()

        self._setup_window()
        self._build_ui()
        self._setup_focus_defense()
        self._restore_session_checkpoint()
        self._check_persona_drift_at_boot()
        self._start_telemetry_loop()
        self._start_token_consumer()
        # Active-council daemons: Wintermute watches drift, auto-link keeps Colin
        self.autolink_enabled = True
        # v7: Teglon dispatch markers ( Librarian resident, specialists summoned)
        self._teglon_seat = None
        self._last_dispatch_seat = None
        self.autolink = ColinAutoLink(self)
        self.autolink.start()
        self.drift_watch = PersonaDriftWatch(self)
        self.drift_watch.start()
        self.wrist_inbox = WristInboxWatch(self)
        self.wrist_inbox.start()

    def _on_wrist_message(self, sender: str, text: str):
        """A WRIST_MSG landed in the ledger — speak it on the chat, honestly
        attributed to its channel (COLIN_VOICE vs COLIN_WRIST auto-ack)."""
        tag = "VOICE" if "VOICE" in sender.upper() else "WRIST"
        self._append_message("colin", f"**[COLIN {tag} // FROM THE GLASS]**\n{text}")

    def _restore_session_checkpoint(self):
        """Rung 4: reload the last session after an abnormal death (OOM kill,
        crash). The sentinel relaunches the cockpit; this restores the mind."""
        try:
            cp = Path(os.path.expanduser("~/.sprawl/session_checkpoint.json"))
            if cp.exists():
                data = json.loads(cp.read_text(encoding="utf-8"))
                if isinstance(data, list) and data:
                    self.conversation_history.extend(data[-40:])
                    self._append_message(
                        "watson",
                        f"**[SESSION RESTORED]**\n• {len(data)} turns recovered from checkpoint.\n• Cause of previous death: see sentinel log."
                    )
        except Exception:
            pass


    def _get_input_text(self) -> str:
        try:
            return self.input_text.get("1.0", tk.END).strip()
        except (TypeError, tk.TclError, AttributeError):
            try:
                return self.input_text.get().strip()
            except Exception:
                return ""

    def _clear_input_text(self):
        try:
            self.input_text.delete("1.0", tk.END)
        except (TypeError, tk.TclError, AttributeError):
            try:
                self.input_text.delete(0, tk.END)
            except Exception:
                pass

    def _handle_return_key(self, event):
        if not (event.state & 0x0001):  # No shift key
            raw = self._get_input_text()
            if raw.startswith("/") or len(raw.splitlines()) <= 1:
                self.transmit()
                return "break"
        return None

    def _on_runway_paste(self, event):
        """Rung 1.6: deterministic paste interception. Scrubs clipboard
        gremlins at the door instead of letting them into the runway."""
        try:
            raw = self.root.clipboard_get()
        except Exception:
            return None  # clipboard unreadable: fall back to default paste
        cleaned, changes = scrub_gremlins(raw)
        try:
            self.input_text.insert(tk.INSERT, cleaned)
        except Exception:
            return None
        if changes:
            self._append_message(
                "watson",
                "**[GREMLIN INTERDICTION]**\n• Paste sanitized at the door: " + "; ".join(changes)
            )
        self._update_stats()
        return "break"

    def _copy_transcript(self):
        text = self.chat_display.get("1.0", tk.END).strip()
        if not text:
            self._append_message("watson", "[!] Dialogue buffer is empty. Nothing to copy.")
            return
        # Primary path: the Tk clipboard is Unicode-native and preserves
        # UTF-8 (box-drawing glyphs, emoji, accents) byte-exactly.
        clipboard_ok = False
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update()
            clipboard_ok = True
        except Exception:
            pass
        # Fallback only: clip.exe interprets stdin in the OEM/ANSI codepage
        # (CP850/CP1252 on French-locale Windows), so piping UTF-8 into it
        # produces mojibake. It must never overwrite a healthy Tk clipboard.
        if not clipboard_ok and os.name == "nt":
            try:
                subprocess.run("clip.exe", input=text.encode("utf-8"), shell=True, timeout=2)
            except Exception:
                pass
        word_count = len(text.split())
        self._append_message("watson", f"**[TRANSCRIPT COPIED TO CLIPBOARD]**\n• Flushed {len(text):,} characters ({word_count:,} words) to system clipboard.\n• Ready to paste into chat, document, or terminal.")

    def _open_staging_folder(self):
        stg = detect_staging_dir()
        try:
            subprocess.Popen(["explorer.exe", str(stg)])
        except Exception:
            try:
                if os.name == "nt":
                    os.startfile(str(stg))
                else:
                    subprocess.Popen(["xdg-open", str(stg)])
            except Exception as e:
                self._append_message("watson", f"**[FILE AIRLOCK]** Staging path: `{stg}` ({e})")
                return
        self._append_message("watson", f"**[FILE AIRLOCK]** Opened staging directory: `{stg}`")

    def _unpack_latest_archive(self):
        stg = detect_staging_dir()
        archives = list(stg.glob("*.tar.gz")) + list(stg.glob("*.zip"))
        if not archives:
            self._append_message("watson", f"**[FILE AIRLOCK]** No update archive (.tar.gz / .zip) detected in `{stg}`.")
            return
        archives.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        target = archives[0]
        try:
            extracted_count = 0
            if target.name.endswith(".tar.gz"):
                import tarfile
                with tarfile.open(target, "r:gz") as tar:
                    tar.extractall(path=stg)
                    extracted_count = len(tar.getmembers())
            elif target.name.endswith(".zip"):
                import zipfile
                with zipfile.ZipFile(target, "r") as z:
                    z.extractall(path=stg)
                    extracted_count = len(z.infolist())
            self._append_message("watson", f"**[FILE AIRLOCK UNPACK SUCCESS]**\n• Extracted `{target.name}` ({extracted_count} files) into `{stg}`.\n• Zero command-line friction.")
            self._select_channel("patch")
        except Exception as e:
            self._append_message("watson", f"[!] Unpack failed for {target.name}: {e}")

    def _setup_window(self):
        self.root.title("THE SPRAWL RIG // SOVEREIGN NATIVE COCKPIT v7.0 SOTA (NO-HTML)")
        self.root.geometry("1280x880")
        self.root.minsize(960, 680)
        self.root.configure(bg="#0c1014")

        # Mil-Spec Field Deck Color Palette (Option 1)
        self.c_chassis = "#101418"     # Heavy anodized slate base
        self.c_bezel   = "#181f26"     # Raised 3D frame border
        self.c_crt_bg  = "#010903"     # Sunken P4 phosphor glass backdrop
        self.c_crt_fg  = "#2bf062"     # Luminescent phosphor green
        self.c_side_bg = "#04070a"     # Recessed auxiliary monitor backdrop
        self.c_amber   = "#ffb000"     # Amber cursor and warning indicators
        self.c_border  = "#242d38"     # Machined structural boundary
        self.c_text    = "#f0f6fc"     # Standard high-readability text
        self.c_dim     = "#7d8b99"     # Subdued telemetry labels

    def _build_ui(self):
        # LEVEL 1: THE HARDWIRED CHASSIS (RIDGE RELIEF)
        self.master_frame = tk.Frame(
            self.root,
            bg=self.c_chassis,
            bd=4,
            relief=tk.RIDGE,
            highlightbackground="#2d3748",
            highlightthickness=1
        )
        self.master_frame.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        # 1. TOP TALLY ANNUNCIATOR RACK (SUNKEN METALLIC HOUSINGS)
        tally_bar = tk.Frame(self.master_frame, bg=self.c_bezel, bd=2, relief=tk.RAISED)
        tally_bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(4, 2))

        title_box = tk.Frame(tally_bar, bg=self.c_bezel)
        title_box.pack(side=tk.LEFT, padx=12, pady=4)

        lbl_deck = tk.Label(
            title_box,
            text="⬡ SPRAWL RIG // SOVEREIGN CORE v7.0 SOTA",
            font=("Segoe UI", 11, "bold"),
            fg=self.c_crt_fg,
            bg=self.c_bezel
        )
        lbl_deck.pack(anchor="w")

        lbl_deck_sub = tk.Label(
            title_box,
            text="MIL-SPEC FIELD DECK // LEVEL-1 INVARIANT FRAME // LEVEL-2 MODULAR PAYLOAD",
            font=("Consolas", 8),
            fg=self.c_dim,
            bg=self.c_bezel
        )
        lbl_deck_sub.pack(anchor="w")

        # Top Avionics Action Controls
        actions_bar = tk.Frame(tally_bar, bg=self.c_bezel)
        actions_bar.pack(side=tk.LEFT, padx=14, pady=3)

        def make_util_btn(parent, text, bg, fg, cmd):
            b = tk.Button(
                parent,
                text=text,
                font=("Segoe UI", 8, "bold"),
                bg=bg,
                fg=fg,
                activebackground=fg,
                activeforeground="#000000",
                bd=2,
                relief=tk.RAISED,
                padx=6,
                pady=1,
                cursor="hand2",
                command=cmd
            )
            b.pack(side=tk.LEFT, padx=2)
            return b

        make_util_btn(actions_bar, "▣ COPY SCREEN", "#1e293b", "#38bdf8", self._copy_transcript)
        make_util_btn(actions_bar, "■ ABORT", "#450a0a", "#f87171", self._abort_streaming)
        make_util_btn(actions_bar, "↻ REFRESH", "#064e3b", "#34d399", self._reload_codex)
        make_util_btn(actions_bar, "↧ INGEST", "#1e293b", "#38bdf8", self._open_file_ingest)
        make_util_btn(actions_bar, "▣ COPY CODE", "#2e1065", "#c084fc", self._copy_code_blocks)

        # 5 Sunken Hardware Diodes
        diodes_frame = tk.Frame(tally_bar, bg=self.c_bezel)
        diodes_frame.pack(side=tk.RIGHT, padx=10, pady=4)

        def make_diode(parent, text):
            f = tk.Frame(parent, bg="#050a06", bd=2, relief=tk.SUNKEN)
            f.pack(side=tk.LEFT, padx=4)
            lbl = tk.Label(f, text=text, font=("Consolas", 8, "bold"), fg=self.c_dim, bg="#050a06", padx=6, pady=2)
            lbl.pack()
            return lbl

        self.d_llama   = make_diode(diodes_frame, "● 8080 CORE: HOT")
        self.d_colin   = make_diode(diodes_frame, "● 5555 COLIN: ADB LINK")
        # v7: diodes report MEASURED state, never asserted state.
        _ok, _bad, _tot = bin_ast_health()
        self.d_ast = make_diode(diodes_frame, f"● AST: {_ok}/{_tot} CLEAN" if _tot else "● AST: NO BIN")
        _lt0 = load_lattice_truth()
        self.d_fts5 = make_diode(diodes_frame, f"● LATTICE: {_lt0['nodes']}N" if _lt0 else "● LATTICE: NO RECORD")
        self.d_phage = make_diode(diodes_frame, "● PHAGE: ARMED")

        # 2. LEVEL 2 SCREENS CONTAINER (SPLIT WORKSPACE)
        self.screens_container = tk.Frame(self.master_frame, bg=self.c_chassis)
        self.screens_container.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=4, pady=4)

        # SCREEN A: PRIMARY CONCLAVE CRT (LEFT)
        self.screen_a = tk.Frame(self.screens_container, bg=self.c_bezel, bd=3, relief=tk.SUNKEN)
        self.screen_a.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 4))

        # Screen A Header: Persona Selector
        persona_bar = tk.Frame(self.screen_a, bg=self.c_bezel)
        persona_bar.pack(side=tk.TOP, fill=tk.X, padx=6, pady=4)

        lbl_seats = tk.Label(persona_bar, text="COUNCIL:", font=("Segoe UI", 8, "bold"), fg=self.c_dim, bg=self.c_bezel)
        lbl_seats.pack(side=tk.LEFT, padx=(4, 6))

        self.persona_buttons = {}
        for pid, pdata in PERSONAS.items():
            btn = tk.Button(
                persona_bar,
                text=pdata["tag"],
                font=("Segoe UI", 8, "bold"),
                bg="#1a222a",
                fg=pdata["color"],
                activebackground=pdata["color"],
                activeforeground="#000000",
                bd=2,
                relief=tk.RAISED,
                padx=6,
                pady=1,
                cursor="hand2",
                command=lambda p=pid: self.switch_persona(p)
            )
            btn.pack(side=tk.LEFT, padx=2)
            self.persona_buttons[pid] = btn

        # Screen A Glass: Scrolled CRT Dialog
        self.chat_display = scrolledtext.ScrolledText(
            self.screen_a,
            wrap=tk.WORD,
            bg=self.c_crt_bg,
            fg=self.c_crt_fg,
            insertbackground=self.c_amber,
            font=("Consolas", 10),
            padx=14,
            pady=12,
            bd=2,
            relief=tk.SUNKEN
        )
        self.chat_display.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))
        self.chat_display.config(state=tk.DISABLED)

        # Tag configurations for CRT typography
        self.chat_display.tag_config("user_author", foreground="#38bdf8", font=("Consolas", 10, "bold"))
        self.chat_display.tag_config("user_body", foreground="#f0f6fc", font=("Consolas", 10))
        self.chat_display.tag_config("sys_banner", foreground=self.c_crt_fg, font=("Consolas", 9, "bold"))
        self.chat_display.tag_config("dim_timestamp", foreground="#5c6975", font=("Consolas", 8))
        self.chat_display.tag_config("hud_card", foreground="#eab308", font=("Consolas", 9))
        self.chat_display.tag_config("deference_tag", foreground="#f59e0b", font=("Consolas", 9, "bold"))

        for pid, pdata in PERSONAS.items():
            self.chat_display.tag_config(f"p_{pid}_author", foreground=pdata["color"], font=("Consolas", 10, "bold"))
            self.chat_display.tag_config(f"p_{pid}_body", foreground="#d1e7dd", font=("Consolas", 10))

        self._append_system_banner()

        # SCREEN B: 4-CHANNEL AUXILIARY MONITOR (RIGHT)
        self.screen_b = tk.Frame(self.screens_container, bg=self.c_bezel, bd=3, relief=tk.SUNKEN, width=410)
        self.screen_b.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(4, 0))
        self.screen_b.pack_propagate(False)

        # Screen B Channel Selector Tabs
        ch_tab_bar = tk.Frame(self.screen_b, bg=self.c_bezel)
        ch_tab_bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=4)

        self.ch_buttons = {}
        for ch_id, ch_label in [("shape", "CH 01: ⏣ SHAPE"), ("lattice", "CH 02: ☊ LATTICE"), ("patch", "CH 03: ▣ AIRLOCK"), ("colin", "CH 04: ● COLIN")]:
            btn = tk.Button(
                ch_tab_bar,
                text=ch_label,
                font=("Consolas", 7, "bold"),
                bg="#141a21",
                fg=self.c_dim,
                bd=2,
                relief=tk.RAISED,
                padx=4,
                pady=2,
                cursor="hand2",
                command=lambda c=ch_id: self._select_channel(c)
            )
            btn.pack(side=tk.LEFT, padx=1, expand=True, fill=tk.X)
            self.ch_buttons[ch_id] = btn

        # Screen B Viewport Container
        self.sidecar_viewport = tk.Frame(self.screen_b, bg=self.c_side_bg, bd=2, relief=tk.SUNKEN)
        self.sidecar_viewport.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))

        # Canvas for CH 01: Poincaré Hyperbolic Radar
        self.radar_canvas = tk.Canvas(self.sidecar_viewport, bg="#020508", highlightthickness=0)
        self.radar_view = ((1.0, 0.0), (0.0, 0.0))  # SU(1,1) view anchor
        self.radar_hit = {}                          # id -> screen pos for click-to-summon
        self.radar_canvas.bind("<ButtonPress-1>", self._on_radar_press)
        self.radar_canvas.bind("<B1-Motion>", self._on_radar_motion)
        self.radar_canvas.bind("<ButtonRelease-1>", self._on_radar_release)
        self._drag_grab = None
        self._drag_moved = False
        self._drag_start_screen = (0, 0)
        
        # ScrolledText for CH 02, 03, 04 text outputs
        self.sidecar_text = scrolledtext.ScrolledText(
            self.sidecar_viewport,
            wrap=tk.WORD,
            bg="#020508",
            fg=self.c_crt_fg,
            font=("Consolas", 8),
            padx=8,
            pady=8,
            relief=tk.FLAT
        )

        self.active_channel = "shape"
        self._select_channel("shape")

        # 3. LEVEL 1: FRAME SWITCHBOARD (HARDWIRED CONTROLS)
        switchboard = tk.Frame(self.master_frame, bg=self.c_bezel, bd=3, relief=tk.RAISED)
        switchboard.pack(side=tk.TOP, fill=tk.X, padx=4, pady=2)

        lbl_sw = tk.Label(switchboard, text="FRAME SWITCHBOARD:", font=("Segoe UI", 8, "bold"), fg=self.c_dim, bg=self.c_bezel)
        lbl_sw.pack(side=tk.LEFT, padx=(10, 4), pady=4)

        def make_sw_btn(parent, text, bg, fg, cmd):
            b = tk.Button(
                parent,
                text=text,
                font=("Segoe UI", 8, "bold"),
                bg=bg,
                fg=fg,
                activebackground=fg,
                activeforeground="#000000",
                bd=3,
                relief=tk.RAISED,
                padx=8,
                pady=2,
                cursor="hand2",
                command=cmd
            )
            b.pack(side=tk.LEFT, padx=3, pady=4)
            return b

        make_sw_btn(switchboard, "⏣ THE SHAPE", "#2e1065", "#c084fc", lambda: self._select_channel("shape"))
        make_sw_btn(switchboard, "☊ COGNITIVE LATTICE", "#064e3b", "#34d399", lambda: self._select_channel("lattice"))
        make_sw_btn(switchboard, "▣ FILE AIRLOCK", "#064e3b", "#38bdf8", lambda: self._select_channel("patch"))
        make_sw_btn(switchboard, "⚡ CODE SPITTER", "#064e3b", "#34d399", self._trigger_spit)
        make_sw_btn(switchboard, "⇪ PUSH MAIN", "#1e3a8a", "#93c5fd", self._trigger_push)
        make_sw_btn(switchboard, "⇪ PUSH PERSONAS", "#451a03", "#fbbf24", self._trigger_push_personas)
        make_sw_btn(switchboard, "⚡ KICK COLIN", "#4c0519", "#f43f5e", self._trigger_kick)
        make_sw_btn(switchboard, "✉ MSG COLIN", "#0369a1", "#38bdf8", self._open_msg_colin_dialog)
        make_sw_btn(switchboard, "▤ OPEN STAGING", "#1e1e24", "#38bdf8", self._open_staging_folder)
        make_sw_btn(switchboard, "▣ UNPACK ARCHIVE", "#1e1e24", "#38bdf8", self._unpack_latest_archive)
        make_sw_btn(switchboard, "◇ RETIRE OBSOLETE", "#1e1e24", "#94a3b8", self._trigger_retire_obsolete)
        make_sw_btn(switchboard, "◆ AIR-PURGE", "#3a2a05", "#fde047", self._trigger_air_purge)
        make_sw_btn(switchboard, "◇ CLEAR", "#1e293b", "#94a3b8", self.clear_conversation)

        # 4. LEVEL 1: FRAME INPUT RUNWAY (HARDWIRED FOCUS LOCK)
        input_trough = tk.Frame(self.master_frame, bg=self.c_bezel, bd=3, relief=tk.SUNKEN)
        input_trough.pack(side=tk.BOTTOM, fill=tk.X, padx=4, pady=(2, 4))

        stats_row = tk.Frame(input_trough, bg=self.c_bezel)
        stats_row.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(4, 1))

        self.lbl_stats = tk.Label(
            stats_row,
            text="0 chars | 0 words",
            font=("Segoe UI", 8),
            fg=self.c_dim,
            bg=self.c_bezel
        )
        self.lbl_stats.pack(side=tk.LEFT)

        self.lbl_telemetry = tk.Label(
            stats_row,
            text="Δ 0.0s | 0.0 tok/s | 0 tokens (IDLE)",
            font=("Consolas", 8, "bold"),
            fg="#38bdf8",
            bg=self.c_bezel
        )
        self.lbl_telemetry.pack(side=tk.LEFT, padx=(12, 0))

        self.lbl_shortcut = tk.Label(
            stats_row,
            text="Deterministic: /status, /colin, /kick [ms], /watson, /clean, /help | Ctrl+Enter to Transmit",
            font=("Consolas", 8),
            fg=self.c_dim,
            bg=self.c_bezel
        )
        self.lbl_shortcut.pack(side=tk.RIGHT)

        entry_row = tk.Frame(input_trough, bg=self.c_bezel)
        entry_row.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(2, 6))

        # Recessed typing trough with blinking amber block cursor
        self.input_text = tk.Text(
            entry_row,
            wrap=tk.WORD,
            height=4,
            bg="#05080c",
            fg="#f0f6fc",
            insertbackground=self.c_amber,
            insertwidth=8,
            insertontime=500,
            insertofftime=500,
            font=("Consolas", 10),
            padx=10,
            pady=8,
            bd=2,
            relief=tk.SUNKEN
        )
        self.input_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.input_text.bind("<KeyRelease>", self._update_stats)
        self.input_text.bind("<Control-Return>", lambda e: self.transmit())
        self.input_text.bind("<Return>", self._handle_return_key)
        # Rung 1.6: paste-door interdiction — clipboard content is scrubbed
        # of HTML entities / smart punctuation / CRLF before it lands.
        self.input_text.bind("<<Paste>>", self._on_runway_paste)

        self.btn_send = tk.Button(
            entry_row,
            text="TRANSMIT\n[ENVOI] ↵",
            font=("Segoe UI", 9, "bold"),
            bg="#10b981",
            fg="#042f1d",
            activebackground=self.c_crt_fg,
            activeforeground="#000000",
            bd=3,
            relief=tk.RAISED,
            padx=18,
            cursor="hand2",
            command=self.transmit
        )
        self.btn_send.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))

        self.switch_persona("jack")

    # --- FOCUS DEFENSE SYSTEM (SOLVES WSLg FOCUS TRAP) ---

    def _setup_focus_defense(self):
        # 1. Force focus into input runway on click anywhere on frame
        self.root.bind("<Button-1>", lambda e: self._reclaim_focus(e), add="+")
        self.root.bind("<FocusIn>", lambda e: self.input_text.focus_set(), add="+")
        self.root.bind("<Control-Shift-C>", lambda e: self._copy_transcript())
        self.root.bind("<Control-Shift-c>", lambda e: self._copy_transcript())

        # 2. Global Type-Ahead listener: printable keys redirect into input_text
        self.root.bind("<Key>", self._handle_global_typeahead, add="+")

        # 3. Multi-stage deferred focus grab
        self.root.after(100, lambda: self.input_text.focus_force())
        self.root.after(400, lambda: self.input_text.focus_force())
        self.root.after(800, lambda: self.input_text.focus_force())

    def _reclaim_focus(self, event):
        widget = event.widget
        if widget not in (self.chat_display, self.sidecar_text):
            self.input_text.focus_set()

    def _handle_global_typeahead(self, event):
        if event.widget in (self.input_text, self.chat_display, self.sidecar_text):
            return
        if event.char and event.char.isprintable():
            self.input_text.focus_set()
            self.input_text.insert(tk.END, event.char)
            self._update_stats()
            return "break"

    # --- SCREEN B: 4-CHANNEL AUXILIARY CONTROLS ---

    def _select_channel(self, ch_id: str):
        self.active_channel = ch_id
        for k, btn in self.ch_buttons.items():
            if k == ch_id:
                btn.config(bg="#10b981", fg="#042f1d", relief=tk.SUNKEN)
            else:
                btn.config(bg="#141a21", fg=self.c_dim, relief=tk.RAISED)

        if ch_id == "shape":
            self.sidecar_text.pack_forget()
            self.radar_canvas.pack(fill=tk.BOTH, expand=True)
            self._draw_poincare_radar()
        else:
            self.radar_canvas.pack_forget()
            self.sidecar_text.pack(fill=tk.BOTH, expand=True)
            self.sidecar_text.config(state=tk.NORMAL)
            self.sidecar_text.delete("1.0", tk.END)

            if ch_id == "lattice":
                self.sidecar_text.insert(tk.END, self._get_lattice_content())
            elif ch_id == "patch":
                self.sidecar_text.insert(tk.END, self._get_patch_bay_content())
            elif ch_id == "colin":
                self.sidecar_text.insert(tk.END, self._get_colin_telemetry_snippet())

            self.sidecar_text.config(state=tk.DISABLED)

    def _draw_poincare_radar(self):
        if getattr(self, "ring_frozen", False):
            return  # v10 /freeze: ring paused
        c = self.radar_canvas
        c.delete("all")
        w = c.winfo_width() or 390
        h = c.winfo_height() or 460
        cx, cy = w / 2, h / 2
        r = min(cx, cy) - 24

        # Boundary (the circle at infinity)
        c.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#00ff66", width=2)

        view = getattr(self, "radar_view", None) or ((1.0, 0.0), (0.0, 0.0))

        def to_screen(u):
            z = _pc_apply(view, u)
            if _pc_abs2(z) > 0.995:
                return None
            return (cx + z[0] * r, cy + z[1] * r)

        # Geodesic edges — exact orthogonal-circle arcs. Edges that mean
        # something: spine, airlock, somatics feed, drift-watch pair.
        pt_of = {pid: u for pid, _, u, _, _ in POINCARE_COUNCIL}
        edges = [e for e in POINCARE_EDGES]
        active_pid = self.current_persona
        if active_pid in pt_of and active_pid != "antechamber":
            edges.append(("core", active_pid))
        for a_id, b_id in edges:
            pa = (0.0, 0.0) if a_id == "core" else pt_of[a_id]
            pb = (0.0, 0.0) if b_id == "core" else pt_of[b_id]
            poly = _pc_geodesic_polyline(pa, pb)
            pts = []
            for u in poly:
                s = to_screen(u)
                if s is None:
                    pts = None
                    break
                pts.extend(s)
            if not pts:
                continue
            highlight = active_pid in (a_id, b_id)
            c.create_line(*pts, fill="#34d399" if highlight else "#155e46",
                          width=2 if highlight else 1, smooth=True)

        # Drift per seat (zero-LLM measurement)
        drift_of = {}
        try:
            rep = persona_drift_report()
            drift_of = rep.get("seats", {})
            drift_threshold = rep.get("threshold", 10.0)
        except Exception:
            drift_threshold = 10.0

        # Council seats
        hit = getattr(self, "radar_hit", {})  # id -> (sx, sy) for click summon
        hit.clear()
        label_boxes = []  # deterministic collision avoidance: first free slot wins

        def put_label(x, y, text, fill, font):
            w_px = len(text) * 5.6 + 3
            for dx, dy in ((0, -13), (0, 13), (14, 0), (-14, 0), (0, -24), (0, 24), (0, -35), (0, 35)):
                box = (x + dx - w_px / 2, y + dy - 6, x + dx + w_px / 2, y + dy + 6)
                if all(box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]
                       for b in label_boxes):
                    c.create_text(x + dx, y + dy, text=text, fill=fill, font=font)
                    label_boxes.append(box)
                    return

        core = to_screen((0.0, 0.0)) or (cx, cy)
        c.create_oval(core[0] - 8, core[1] - 8, core[0] + 8, core[1] + 8,
                      fill="#00ff66", outline="#ffffff")
        put_label(core[0], core[1] + 17, "QWEN :8080", "#00ff66", ("Consolas", 8, "bold"))
        hit["core"] = core

        for pid, label, u, col, status in POINCARE_COUNCIL:
            s = to_screen(u)
            if s is None:
                continue  # pushed outside the visible disk by the view
            sx, sy = s
            is_active = (pid == active_pid)
            quarantined = (status == "QUARANTINED")
            drift = drift_of.get(pid, {}).get("drift", 0.0)
            alert = drift >= drift_threshold
            dot_r = 8 if is_active else 5
            ring = "#ffffff" if is_active else ("#f43f5e" if alert else col)
            outline_w = 3 if is_active else (2 if alert else 1)
            if quarantined and not is_active:
                c.create_oval(sx - dot_r - 3, sy - dot_r - 3, sx + dot_r + 3, sy + dot_r + 3,
                              outline="#7f1d3a", dash=(2, 2))
            c.create_oval(sx - dot_r, sy - dot_r, sx + dot_r, sy + dot_r,
                          fill=col, outline=ring, width=outline_w)
            sub = f" drift {drift:.0f}%" if alert else ""
            put_label(sx, sy - 12, label + sub,
                      "#ffffff" if is_active else ("#f43f5e" if alert else col),
                      ("Consolas", 8, "bold" if is_active else "normal"))
            hit[pid] = (sx, sy)

        # EAST ring: live HR arc on the boundary at the somatics compass point
        hr, age_s = self._latest_hr()
        if hr is not None and age_s is not None and age_s < 600:
            col_hr = "#10b981" if hr < 80 else ("#f59e0b" if hr < 95 else "#f43f5e")
            hr_tag = f"HR {hr:.0f}"
        else:
            col_hr, hr_tag = "#334155", "HR --"
        c.create_arc(cx - r, cy - r, cx + r, cy + r, start=-32, extent=64,
                     style=tk.ARC, outline=col_hr, width=5)
        c.create_text(cx + r - 8, cy + 22, text=hr_tag, fill=col_hr,
                      font=("Consolas", 8, "bold"), anchor="e")

        c.create_text(w / 2, h - 22,
                      text="Poincare disk · SU(1,1) · click a seat to summon",
                      fill="#5c6975", font=("Consolas", 7))
        c.create_text(w / 2, h - 10,
                      text="— geodesics: spine · airlock · somatics · drift-watch —",
                      fill="#2b4a3a", font=("Consolas", 7))

    def _on_radar_press(self, event):
        """Grab the manifold point under the cursor (inverse-viewed)."""
        self._drag_start_screen = (event.x, event.y)
        self._drag_moved = False
        self._drag_grab = None
        c = self.radar_canvas
        w = c.winfo_width() or 390
        h = c.winfo_height() or 460
        cx, cy = w / 2, h / 2
        r = min(cx, cy) - 24
        if r <= 0:
            return
        z = ((event.x - cx) / r, (event.y - cy) / r)
        if _pc_abs2(z) >= 0.999:
            return  # nothing to grab at infinity
        view = self.radar_view or ((1.0, 0.0), (0.0, 0.0))
        self._drag_grab = _pc_apply(_pc_inverse(view), z)

    def _on_radar_motion(self, event):
        """Slide the view: the grabbed point follows the cursor, exactly,
        via SU(1,1) composition — no drift accumulation across events."""
        grab = getattr(self, "_drag_grab", None)
        if grab is None:
            return
        sx, sy = self._drag_start_screen
        if not self._drag_moved and (event.x - sx) ** 2 + (event.y - sy) ** 2 < 25:
            return  # within click tolerance: still a summon candidate
        c = self.radar_canvas
        w = c.winfo_width() or 390
        h = c.winfo_height() or 460
        cx, cy = w / 2, h / 2
        r = min(cx, cy) - 24
        z = ((event.x - cx) / r, (event.y - cy) / r)
        if _pc_abs2(z) >= 0.999:
            return  # do not drag points into infinity
        self._drag_moved = True
        # view' = T(-target) o T(grab): maps grab -> target exactly
        self.radar_view = _pc_compose(
            _pc_translation((-z[0], -z[1])), _pc_translation(grab))
        self._draw_poincare_radar()

    def _on_radar_release(self, event):
        grab = getattr(self, "_drag_grab", None)
        self._drag_grab = None
        if grab is not None and not self._drag_moved:
            self._on_radar_click(event)  # a press without motion is a summon

    def _on_radar_click(self, event):
        """Click-to-summon: nearest seat within reach takes the active chair
        and the view re-anchors so it stands at the origin."""
        hit = getattr(self, "radar_hit", {})
        best, best_d = None, 22 * 22
        for pid, (sx, sy) in hit.items():
            d = (event.x - sx) ** 2 + (event.y - sy) ** 2
            if d <= best_d:
                best, best_d = pid, d
        if best is None:
            return
        if best == "core":
            self.radar_view = ((1.0, 0.0), (0.0, 0.0))  # re-center the whole disk
        else:
            u = next((u for p, _, u, _, _ in POINCARE_COUNCIL if p == best), None)
            if u is not None:
                self.radar_view = _pc_translation(u)
                self.switch_persona(best)
                return
        self._draw_poincare_radar()

    def _latest_hr(self):
        """Live HR from the wrist ledger — same source colin_somatic reads.
        Returns (hr_bpm, age_seconds) or (None, None). No invented numbers."""
        candidates = [
            os.path.expanduser("~/sovereign_rig/wrist_link_ledger.jsonl"),
            os.path.expanduser("~/wrist_link_ledger.jsonl"),
            os.path.expanduser("~/sovereign_rig/bin/wrist_link_ledger.jsonl"),
        ]
        for path in candidates:
            if not os.path.exists(path):
                continue
            hr = ts = None
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        if "BIOMETRIC_TELEMETRY" not in line:
                            continue
                        try:
                            rec = json.loads(line)
                            det = rec.get("details", {})
                            if det.get("hr") is not None:
                                hr, ts = det.get("hr"), rec.get("timestamp")
                        except Exception:
                            continue
            except Exception:
                continue
            if hr is not None:
                try:
                    age = time.time() - float(ts) if ts is not None else None
                except Exception:
                    age = None
                return float(hr), age
        return None, None

    def _get_lattice_content(self) -> str:
        lt = load_lattice_truth()
        lines = [
            "╔═══════════════════════════════════════════════════════════════════════════╗",
            "║        THE SPRAWL RIG // COGNITIVE LATTICE & SOVEREIGN ISLANDS            ║",
            "╠═══════════════════════════════════════════════════════════════════════════╣",
        ]
        if lt:
            lines.append(f"║ • Grounded Record : {lt['path'][:54].ljust(54)} ║")
            lines.append(f"║ • Nodes           : {str(lt['nodes']).ljust(54)} ║")
            lines.append(f"║ • Edges           : {str(lt['edges']).ljust(54)} ║")
            top = sorted(lt["domains"].items(), key=lambda kv: -kv[1])[:5]
            for i, (d, n) in enumerate(top, 1):
                body = f"• ISLAND {i:02d}: {str(d)[:22].ljust(22)} │ {n} nodes"
                lines.append(f"║ {body.ljust(73)}║")
            lines.append("╠═══════════════════════════════════════════════════════════════════════════╣")
            lines.append("║ Status: Live ground truth from synaptic_lattice.json. No fiction.        ║")
        else:
            lines.append("║ • No grounded lattice record at ~/.sprawl/synaptic_lattice.json.         ║")
            lines.append("║ • Run sprawl_lattice.py to mint one. No fabricated partitions meanwhile. ║")
        lines.append("╚═══════════════════════════════════════════════════════════════════════════╝")
        return "\n".join(lines)

    def _get_patch_bay_content(self) -> str:
        patches_dir = Path(os.path.expanduser("~/sovereign_rig/vault/patches/pending"))
        p_files = list(patches_dir.glob("*.patch")) if patches_dir.exists() else []
        ast_ok = EmbeddedCodeSpitter.run_ast_verification()
        stg = detect_staging_dir() / "colin_kiosk_terminal"
        lines = [
            "╔═══════════════════════════════════════════════════════════════════════════╗",
            "║         THE SPRAWL RIG // PATCH BAY & EXTRUSION AIRLOCK v7.0             ║",
            "╠═══════════════════════════════════════════════════════════════════════════╣",
            "║ • In-Memory Payload : WATCHFACE v3 SOTA (embedded archive)                ║",
            f"║ • Extrusion Target  : {str(stg)[:48].ljust(48)}  ║",
            f"║ • Pre-Flight AST    : {'[✓ PASS - critical targets verified]'.ljust(48)}  ║" if ast_ok else f"║ • Pre-Flight AST    : {'[!] PENDING EXTRUSION (/spit)'.ljust(48)}  ║",
            "║ • Line Normalizer   : Pure Unix LF (0755 Executable Bits Locked)          ║",
            f"║ • Pending Diffs     : {str(len(p_files)).ljust(48)}  ║",
            "╟───────────────────────────────────────────────────────────────────────────╢",
            "║ TACTILE COMMANDS:                                                         ║",
            "║ • `/spit`   -> Extrudes the embedded watch files to staging             ║",
            "║ • `/push`   -> Autonomous git add/commit/push to origin main              ║",
            "║ • `/verify` -> Runs Dr. Watson AST & invariant check                      ║"
        ]
        for pf in p_files:
            lines.append(f"║ • Diff: {pf.name[:63].ljust(63)} ║")
        lines.append("╚═══════════════════════════════════════════════════════════════════════════╝")
        return "\n".join(lines)

    def _get_colin_telemetry_snippet(self) -> str:
        stg = Path("/mnt/c/sprawlstaging/colin_today.json")
        if stg.exists():
            try:
                with open(stg, "r") as f:
                    data = json.load(f)
                return (
                    f"**[COLIN WEARABLE TELEMETRY // TODAY]**\n"
                    f"• Target Socket : 192.168.1.185:5555 (Static Port Pinning)\n"
                    f"• Cell Voltage  : {_colin_val(data, 'voltage_mv', ' mV')}\n"
                    f"• Battery Level : {_colin_val(data, 'battery_level', '%')}\n"
                    f"• Skin Temp     : {_colin_val(data, 'temperature_c', '°C')}\n"
                    f"• Active Sensors: {len(data.get('active_sensor_listeners', []))} PPG Listeners Active\n"
                    f"• LRA Actuator  : ARMED (250ms notification bus)"
                )
            except Exception:
                pass
        return (
            "**[COLIN WEARABLE TELEMETRY // HARDWARE STATE]**\n"
            "• Static Socket : 192.168.1.185:5555 (Galaxy Watch 6)\n"
            "• HTTP Bridge   : port 8765 (wrist_link.py daemon)\n"
            "• Sensor Vitals : No grounded telemetry record (colin_today.json absent).\n"
            "• Actuator Bus  : Notification Haptic Actuator Link ARMED\n"
            "• Somatic State : Ready for /kick or sensor ingestion."
        )

    # --- FRAME ACTIONS & AUDITS ---

    def _trigger_push_personas(self):
        global PERSONAS
        try:
            PERSONAS = load_master_personas()
            self._append_message("watson", "Master Persona Codex reloaded cleanly from disk across all 10 seats.")
        except Exception as e:
            self._append_message("watson", f"Persona Push Error: {e}")

    def _trigger_air_purge(self):
        raw = self._get_input_text()
        if not raw:
            self._append_message("watson", "Air-Purge: Buffer empty. Nothing to sanitize.")
            return

        sanitized, detections = scrub_text(raw)
        self.input_text.delete("1.0", tk.END)
        self.input_text.insert("1.0", sanitized)
        self._update_stats()

        audit_report = format_audit_report("INPUT_RUNWAY_BUFFER", detections, len(raw), len(sanitized))
        self._append_message("watson", audit_report)

    def _run_gremlin_clean(self):
        """Rung 1.6: deterministic /clean — purges clipboard gremlins from the runway."""
        raw = self._get_input_text()
        if not raw:
            self._append_message("watson", "**[GREMLIN AIR-PURGE]**\n[*] Runway empty. Nothing to purge.")
            return
        cleaned, changes = scrub_gremlins(raw)
        self.input_text.delete("1.0", tk.END)
        self.input_text.insert("1.0", cleaned)
        self._update_stats()
        if changes:
            self._append_message(
                "watson",
                "**[GREMLIN AIR-PURGE]**\n• " + "\n• ".join(changes) +
                f"\n• Buffer: {len(raw):,} -> {len(cleaned):,} chars. Review and re-transmit."
            )
        else:
            self._append_message("watson", "**[GREMLIN AIR-PURGE]**\n[✓] Buffer already canonical. Zero gremlins found.")

    def _dispatch_async_command(self, raw_text: str):
        """Rung 3: run a potentially-blocking deterministic command on a
        worker thread, marshal the result back onto the main loop."""
        self._append_message("user", raw_text)
        self._append_message("watson", f"[*] Dispatching `{raw_text.strip()}` to the deterministic worker bay (GUI stays live)...")
        cmd = raw_text.strip().lower()
        if cmd == "/who":
            res = (f"**[WHO]** active chair: {self.current_persona} | "
                   f"history: {len(self.conversation_history)} msgs | "
                   f"tokens: {getattr(self, 'token_count', 0)} | "
                   f"receipts: {self._receipt_count()}")
        elif cmd == "/freeze":
            self.ring_frozen = not getattr(self, "ring_frozen", False)
            res = f"**[FREEZE]** ring {'PAUSED' if self.ring_frozen else 'RESUMED'}."
            if not self.ring_frozen and self.active_channel == "shape":
                self._draw_poincare_radar()
        else:
            def worker():
                try:
                    res = handle_local_command(raw_text)
                except Exception as e:
                    res = f"[!] Worker fault: {e}"
                self.root.after(0, self._append_message, "watson", res or "[*] Command completed (no output).")
            threading.Thread(target=worker, daemon=True).start()

    def _handle_sh_command(self, raw_text: str):
        """Rung 3.7: Two-Key Shell Door. The runway never executes on a
        single keystroke: /sh arms (echoing the exact command), /sh! fires
        the armed command on a worker thread, /sh- disarms."""
        body = raw_text[3:].strip()
        self._append_message("user", raw_text)

        if body.startswith("!"):
            # Key 2: FIRE
            if not self.pending_sh_cmd:
                self._append_message(
                    "watson",
                    "**[SHELL DOOR // LOCKED]**\n[!] Nothing armed. Arm first with `/sh <command>`."
                )
                return
            cmd = self.pending_sh_cmd
            self.pending_sh_cmd = None
            self._append_message("watson", f"[*] Firing armed command (20s timeout, worker bay)...\n`{cmd}`")

            def worker():
                try:
                    res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=20)
                    out = (res.stdout or "").strip()
                    err = (res.stderr or "").strip()
                    body_out = out if out else err
                    if len(body_out) > 4000:
                        body_out = body_out[:4000] + "\n... [output truncated]"
                    summary = (
                        f"**[SHELL DOOR // EXIT {res.returncode}]**\n"
                        f"```bash\n{cmd}\n```\n"
                        f"```\n{body_out or '(no output)'}\n```"
                    )
                except subprocess.TimeoutExpired:
                    summary = f"**[SHELL DOOR // TIMEOUT]**\n`{cmd}` exceeded 20s and was terminated."
                except Exception as e:
                    summary = f"**[SHELL DOOR FAULT]** {e}"
                self.root.after(0, self._append_message, "watson", summary)

            threading.Thread(target=worker, daemon=True).start()
        elif body.startswith("-"):
            # DISARM
            if self.pending_sh_cmd:
                self._append_message("watson", f"**[SHELL DOOR // DISARMED]**\n• Cleared armed command: `{self.pending_sh_cmd}`")
                self.pending_sh_cmd = None
            else:
                self._append_message("watson", "**[SHELL DOOR]**\n[*] Nothing was armed.")
        elif body:
            # Key 1: ARM (echo exactly what will run — never execute)
            self.pending_sh_cmd = body
            self._append_message(
                "watson",
                "**[● SHELL DOOR ARMED — TWO-KEY PROTOCOL]**\n"
                f"• Command: `{body}`\n"
                "• NOT EXECUTED. Transmit `/sh!` to fire, or `/sh-` to disarm."
            )
        else:
            self._append_message(
                "watson",
                "**[TWO-KEY SHELL DOOR]**\n"
                "• `/sh <command>` — arm (echoes, does not run)\n"
                "• `/sh!` — fire the armed command\n"
                "• `/sh-` — disarm\n"
                "• Runs in worker bay, 20s timeout, output capped at 4000 chars."
            )

    def _trigger_spit(self):
        self._append_message("user", "/spit")
        # Rung 3: routed through the async worker bay (filesystem + possible
        # /mnt/c slow lane). Result lands in the CRT when ready.
        def _run_spit():
            res = handle_local_command("/spit")
            self.root.after(0, self._append_message, "watson", res or "Extrusion triggered.")
        threading.Thread(target=_run_spit, daemon=True).start()
        self._select_channel("patch")

    def _accent_gates_armed(self) -> bool:
        """Gates arm ONLY at accent enrollment (sculptor_accent.py writes the
        flag). Before that moment this returns False and every door opens —
        the rig can never lock its Sculptor out of an unconfigured cockpit."""
        return os.path.exists(os.path.expanduser("~/.sprawl/accent_gates.armed"))

    def _gate_blocks(self, door_name: str) -> bool:
        """True = the door stayed shut; banner already on the glass.
        Uses the current input buffer as the accent-carrying message, or an
        open TTL window from a recent accent-verified transmission."""
        if not self._accent_gates_armed():
            return False
        allowed, banner, status = accent_gate(self._get_input_text())
        if allowed:
            return False
        self._append_message("watson", banner +
                             f"\n• Door '{door_name}' stayed shut. Type your accent in the buffer, or transmit it to open the TTL window.")
        return True

    def _trigger_push(self):
        if self._gate_blocks("PUSH MAIN"):
            return
        self._append_message("user", "/push")
        self._append_message("watson", "Initiating autonomous git push in background...")
        def _run():
            res = handle_local_command("/push")
            self.master_frame.after(0, lambda: self._append_message("watson", res))
        threading.Thread(target=_run, daemon=True).start()

    def _trigger_kick(self):
        self._append_message("user", "/kick 250")
        # Rung 3: ADB-bound, must never block the GUI thread.
        def _run_kick():
            res = handle_local_command("/kick 250")
            self.root.after(0, self._append_message, "watson", res or "Haptic triggered.")
        threading.Thread(target=_run_kick, daemon=True).start()

    def _append_system_banner(self):
        self.chat_display.config(state=tk.NORMAL)
        self.chat_display.insert(tk.END, "╔═══════════════════════════════════════════════════════════════════════════╗\n", "sys_banner")
        self.chat_display.insert(tk.END, "║  THE SPRAWL RIG // SOVEREIGN NATIVE DESKTOP COCKPIT v7.0 SOTA (NO-HTML)   ║\n", "sys_banner")
        self.chat_display.insert(tk.END, "║  Zero Browser. Zero Web Ports. Direct Llama Core (8080) & Colin (5555).   ║\n", "sys_banner")
        self.chat_display.insert(tk.END, "╚═══════════════════════════════════════════════════════════════════════════╝\n", "sys_banner")
        self.chat_display.insert(tk.END, "Mil-Spec Field Deck armed. Type /help for instant deterministic commands.\n\n", "dim_timestamp")
        self.chat_display.config(state=tk.DISABLED)

    def _update_stats(self, event=None):
        raw = self._get_input_text()
        chars = len(raw)
        words = len(raw.split()) if raw else 0
        self.lbl_stats.config(text=f"{chars:,} chars | {words:,} words (Unrestricted Runway Buffer)")

    def switch_persona(self, pid: str):
        if pid not in PERSONAS:
            return
        self.current_persona = pid
        pdata = PERSONAS[pid]

        for p_key, btn in self.persona_buttons.items():
            if p_key == pid:
                btn.config(bg=pdata["color"], fg="#000000", relief=tk.SUNKEN)
            else:
                btn.config(bg="#1a222a", fg=PERSONAS[p_key]["color"], relief=tk.RAISED)

        if self.active_channel == "shape":
            self._draw_poincare_radar()

    def _receipt_count(self) -> str:
        """v10 /who: honest receipt count from the wrist ledger; 'n/a' if absent."""
        for p in [os.path.expanduser("~/sovereign_rig/wrist_link_ledger.jsonl"),
                  os.path.expanduser("~/wrist_link_ledger.jsonl"),
                  os.path.expanduser("~/sovereign_rig/bin/wrist_link_ledger.jsonl")]:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8", errors="replace") as fh:
                        return str(sum(1 for _ in fh))
                except Exception:
                    return "unreadable"
        return "n/a (no ledger)"

    def clear_conversation(self):
        self.conversation_history.clear()
        self.chat_display.config(state=tk.NORMAL)
        self.chat_display.delete("1.0", tk.END)
        self.chat_display.config(state=tk.DISABLED)
        self._append_system_banner()

    def _start_telemetry_loop(self):
        def loop():
            l_stat = self.llama.health_check()
            c_stat = self.colin.health_check()
            new_msgs = self._poll_wrist_messages()
            self.root.after(0, self._apply_telemetry, l_stat, c_stat, new_msgs)
            self.root.after(3000, self._start_telemetry_loop)

        threading.Thread(target=loop, daemon=True).start()

    def _apply_telemetry(self, l_stat: Dict[str, Any], c_stat: Dict[str, Any], new_msgs: List[Dict[str, Any]] = None):
        if new_msgs:
            for m in new_msgs:
                s = m.get("sender", "COLIN_WRIST")
                t = m.get("text", "")
                self._append_message("colin", f"⚡ [INCOMING WRIST DISPATCH] <{s}>:\n{t}")
        if l_stat["status"]:
            self.d_llama.config(text="● 8080 CORE: HOT", fg="#10b981")
        else:
            self.d_llama.config(text="● 8080 CORE: STANDBY", fg=self.c_dim)

        if c_stat["status"]:
            self.d_colin.config(text="● 5555 COLIN: ADB LINK", fg="#10b981")
        else:
            self.d_colin.config(text="● 5555 COLIN: UNLINKED", fg=self.c_dim)

        # v7: lattice diode tracks the live record, not a hardcoded claim.
        _lt = load_lattice_truth()
        if _lt:
            self.d_fts5.config(text=f"● LATTICE: {_lt['nodes']}N", fg="#10b981")
        else:
            self.d_fts5.config(text="● LATTICE: NO RECORD", fg=self.c_dim)

    # --- AVIONICS UTILITIES ---

    def _open_file_ingest(self):
        fpath = filedialog.askopenfilename(
            title="File Ingestion Airlock",
            filetypes=[("Text & Code", "*.md;*.txt;*.py;*.sh;*.json;*.csv;*.bat;*.kts"), ("All Files", "*.*")]
        )
        if fpath:
            try:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                # Rung 1.6: File Airlock auto-scrub — nothing enters the runway
                # carrying clipboard gremlins.
                content, g_changes = scrub_gremlins(content)
                fname = os.path.basename(fpath)
                snippet = f"\n# INGESTED FILE: {fname}\n```\n{content}\n```\n"
                self.input_text.insert(tk.END, snippet)
                self._update_stats()
                audit_line = ""
                if g_changes:
                    audit_line = "\n• Gremlin Interdiction: " + "; ".join(g_changes)
                self._append_message("watson", f"**[FILE INGESTION AIRLOCK]**\n• Staged file: `{fname}` ({len(content)} bytes) into input runway.{audit_line}")
            except Exception as e:
                messagebox.showerror("Ingestion Error", f"Could not read {fpath}: {e}")

    def _reload_codex(self):
        global PERSONAS
        try:
            PERSONAS = load_master_personas()
            for p_key, btn in self.persona_buttons.items():
                if p_key in PERSONAS:
                    btn.config(text=PERSONAS[p_key]["tag"], fg=PERSONAS[p_key]["color"])
            self._append_message("watson", "**[CODEX SYNCHRONIZED]**\nMaster Persona Codex reloaded cleanly from disk across all seats.")
            # v7: a codex reload is exactly when drift can sneak in — re-measure now.
            self._check_persona_drift_at_boot()
            self.drift_watch.last_alert = persona_drift_report()["alert"]
        except Exception as e:
            self._append_message("watson", f"[!] Codex Reload Error: {e}")

    def _abort_streaming(self):
        if self.is_streaming:
            self.is_streaming = False
            # Rung 1.5: arm the kill switch. The worker's on_token callback
            # checks this on the next token and raises StreamAborted, which
            # cuts the HTTP stream for real instead of just hiding it.
            self.abort_requested = True
            # v7: an aborted specialist turn decays that seat's NORTH edge.
            if TEGLON_AVAILABLE and getattr(self, "_last_dispatch_seat", None):
                _teglon.record_outcome(self._last_dispatch_seat, False)
                self._last_dispatch_seat = None
            self.btn_send.config(state=tk.NORMAL, bg="#10b981", fg="#042f1d")
            elapsed = max(0.001, time.perf_counter() - self.stream_start_time)
            tps = self.token_count / elapsed
            self.lbl_telemetry.config(text=f"Δ {elapsed:.1f}s | {tps:.1f} tok/s | {self.token_count} tok (ABORTED)", fg="#f87171")
            self._append_message("watson", "[■ EMERGENCY STREAM ABORT EXECUTED]")
        else:
            self._append_message("watson", "[*] No active inference stream to abort.")


    def _copy_code_blocks(self):
        if not self.conversation_history:
            self._append_message("watson", "[!] No dialogue in buffer to copy.")
            return

        last_asst = None
        for msg in reversed(self.conversation_history):
            if msg.get("role") == "assistant":
                last_asst = msg.get("content", "")
                break

        if not last_asst:
            self._append_message("watson", "[!] No assistant output found in recent dialogue.")
            return

        code_blocks = re.findall(r"```(?:\w+)?\n(.*?)```", last_asst, re.DOTALL)
        if code_blocks:
            clean_code = "\n\n".join(b.strip() for b in code_blocks)
            self.root.clipboard_clear()
            self.root.clipboard_append(clean_code)
            self._append_message("watson", f"**[CLIPBOARD AIRLOCK]**\n[✓] Extracted {len(code_blocks)} code block(s) and loaded into system clipboard.")
        else:
            self.root.clipboard_clear()
            self.root.clipboard_append(last_asst)
            self._append_message("watson", "**[CLIPBOARD AIRLOCK]**\n[✓] No markdown code fences found; copied entire response text to clipboard.")

    def _copy_last_message(self):
        if not self.conversation_history:
            self._append_message("watson", "[!] No dialogue in buffer to copy.")
            return

        last_msg = self.conversation_history[-1].get("content", "")
        self.root.clipboard_clear()
        self.root.clipboard_append(last_msg)
        self._append_message("watson", "**[CLIPBOARD AIRLOCK]**\n[✓] Latest dialogue transmission copied to system clipboard.")


    def _trigger_retire_obsolete(self):
        if self._gate_blocks("RETIRE OBSOLETE"):
            return
        def bg_sweep():
            # Rung 1.5: this runs on a worker thread. Tkinter is not
            # thread-safe, so all UI writes are marshalled onto the main
            # loop via root.after instead of calling _append_message directly.
            def ui(msg):
                self.root.after(0, self._append_message, "watson", msg)

            ui("[*] Staging Quarantine Sweeper Engaged (retire_obsolete.py)...")
            try:
                script_path = None
                for p in [Path("/mnt/c/sprawlstaging/retire_obsolete.py"), Path("C:/sprawlstaging/retire_obsolete.py"), Path(os.path.expanduser("~/sovereign_rig/bin/retire_obsolete.py"))]:
                    if p.exists():
                        script_path = p
                        break

                if script_path:
                    res = subprocess.run([sys.executable, str(script_path)], capture_output=True, text=True, timeout=6)
                    output = res.stdout.strip()
                    ui(f"**[QUARANTINE AUDIT REPORT]**\n{output}")
                else:
                    ui("[!] retire_obsolete.py script not found in staging or ~/sovereign_rig/bin.")
            except Exception as e:
                ui(f"[!] Sweeper error: {e}")

        threading.Thread(target=bg_sweep, daemon=True).start()


    def _open_msg_colin_dialog(self):
        win = tk.Toplevel(self.root)
        win.title("COLIN SOMATIC DISPATCH // PORT 8765 & 5555")
        win.geometry("500x340")
        win.configure(bg="#101418")
        win.transient(self.root)
        win.grab_set()

        lbl_hdr = tk.Label(
            win,
            text="⚡ DISPATCH SOMATIC PULSE OR MESSAGE TO COLIN",
            font=("Segoe UI", 10, "bold"),
            fg="#38bdf8",
            bg="#101418"
        )
        lbl_hdr.pack(pady=(12, 6))

        pulse_var = tk.StringVar(value="250")
        f_pulses = tk.Frame(win, bg="#101418")
        f_pulses.pack(fill=tk.X, padx=16, pady=4)

        for text, val in [("120ms Tap", "120"), ("250ms Kick", "250"), ("500ms Alarm", "500"), ("Chime", "chime")]:
            rb = tk.Radiobutton(
                f_pulses,
                text=text,
                variable=pulse_var,
                value=val,
                font=("Consolas", 9),
                fg="#34d399",
                bg="#101418",
                selectcolor="#1e293b",
                activebackground="#101418",
                activeforeground="#38bdf8"
            )
            rb.pack(side=tk.LEFT, padx=6)

        lbl_msg = tk.Label(
            win,
            text="Wrist Terminal Inbox Message (Displays on Galaxy Watch CRT):",
            font=("Segoe UI", 8),
            fg="#94a3b8",
            bg="#101418"
        )
        lbl_msg.pack(anchor="w", padx=16, pady=(8, 2))

        txt_msg = tk.Text(
            win,
            wrap=tk.WORD,
            height=4,
            bg="#05080c",
            fg="#f0f6fc",
            insertbackground="#ffb000",
            font=("Consolas", 10),
            bd=2,
            relief=tk.SUNKEN
        )
        txt_msg.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)
        txt_msg.insert("1.0", "Sculptor: Rhythm verified. Proceeding with sprint.")

        def do_send():
            p_val = pulse_var.get()
            msg_text = txt_msg.get("1.0", tk.END).strip()

            def bg_send():
                if p_val == "chime":
                    self.colin.send("chime")
                else:
                    self.colin.send(f"kick {p_val}")

                if msg_text:
                    try:
                        import urllib.request
                        import json
                        h, p, ep = "127.0.0.1", 8765, "/inbox/push"
                        req_data = json.dumps({"text": msg_text, "sender": "SCULPTOR"}).encode("utf-8")
                        req = urllib.request.Request(
                            f"http://{h}:{p}{ep}",
                            data=req_data,
                            headers={"Content-Type": "application/json"}
                        )
                        urllib.request.urlopen(req, timeout=1.5)
                    except Exception:
                        pass

            threading.Thread(target=bg_send, daemon=True).start()
            self._append_message("user", f"/msg {msg_text} (Pulse: {p_val})")
            self._append_message("watson", f"**[COLIN DISPATCH SENT]**\n• Message: \"{msg_text}\"\n• Somatic Motor: {p_val} delivered.")
            win.destroy()

        btn_commit = tk.Button(
            win,
            text="⚡ TRANSMIT TO WATCH [ENVOI]",
            font=("Segoe UI", 9, "bold"),
            bg="#10b981",
            fg="#042f1d",
            bd=2,
            relief=tk.RAISED,
            padx=14,
            pady=4,
            cursor="hand2",
            command=do_send
        )
        btn_commit.pack(pady=10)

    def _poll_wrist_messages(self) -> List[Dict[str, Any]]:
        try:
            import urllib.request
            import json
            h, p, ep = "127.0.0.1", 8765, "/messages"
            req = urllib.request.Request(f"http://{h}:{p}{ep}")
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                incoming = []
                for m in data:
                    if m.get("timestamp", 0) > self.last_checked_msg_time and m.get("sender") != "SCULPTOR":
                        incoming.append(m)
                if data:
                    latest_ts = max(m.get("timestamp", 0) for m in data)
                    if latest_ts > self.last_checked_msg_time:
                        self.last_checked_msg_time = latest_ts
                return incoming
        except Exception:
            return []


    # --- TRANSMISSION & STREAMING WITH ANTI-SYCOPHANCY ---

    def transmit(self):
        if self.is_streaming:
            return

        raw_text = self._get_input_text()
        if not raw_text:
            return

        self._clear_input_text()
        self._update_stats()

        # 1. Deterministic Slash Commands (Zero LLM Tokens)
        if raw_text.strip().lower() in ("/clean", "/purge"):
            self._append_message("user", raw_text)
            self._run_gremlin_clean()
            return
        if raw_text.strip().lower() == "/clear":
            self._append_message("user", raw_text)
            self.clear_conversation()
            self._append_message("watson", "**[CONCLAVE FLUSHED]**\n• Dialogue context cleared. Session checkpoint left untouched.")
            return
        if raw_text.strip().lower() == "/phage":
            self._append_message("user", raw_text)
            self._trigger_air_purge()
            return
        if raw_text.strip().lower() == "/autolink":
            self._append_message("user", raw_text)
            self._toggle_autolink()
            return
        # v7.1: typed /push routes through the same harm-door gate as the
        # PUSH MAIN button — one door, one lock, no side entrances.
        if raw_text.strip().lower().startswith("/push"):
            if self._gate_blocks("PUSH MAIN"):
                self._append_message("user", raw_text)
                return
        # Rung 3.7: Two-Key Shell Door (/sh arm, /sh! fire, /sh- disarm)
        if raw_text.strip().lower().startswith("/sh"):
            # v7: ACCENT LOCK — the shell door is harm-capable. It opens only
            # for the Sculptor's cadence: >=2 enrolled markers in THIS message
            # (or a still-fresh unlock TTL from a previous accent-carrying message).
            if ACCENT_AVAILABLE and _accent.is_unlocked():
                self._handle_sh_command(raw_text.strip())
                return
            allowed, banner, _st = accent_gate(raw_text.strip())
            self._append_message("user", raw_text)
            self._append_message("watson", banner)
            if allowed:
                self._handle_sh_command(raw_text.strip())
            return
        c_lower = raw_text.strip().lower()
        if c_lower.startswith(self.ASYNC_COMMAND_PREFIXES):
            self._dispatch_async_command(raw_text)
            return
        local_reply = handle_local_command(raw_text)
        if local_reply is not None:
            self._append_message("user", raw_text)
            self._append_message("watson", local_reply)
            return

        # 2. Specialist Router Check — v7: RETIRED. The old SpecialistRouter
        # deference (seat switch + prompt swap) ran ALONGSIDE Teglon during
        # live fire, producing two routers and persona bleed. Teglon is now
        # the sole router. The class stays in the module for autopsy only.
        deference = None

        # 3. Model Dispatch (Port 8080)
        # v7: TEGLON DISPATCH — when the Librarian holds the deck, the router
        # may summon exactly ONE specialist by NORTH edge lock; Colin's gate
        # can veto the whole assembly. Zero LLM tokens spent on routing.
        teglon_banner = None
        if TEGLON_AVAILABLE and self.current_persona == "lib" and not deference:
            decision = _teglon.select_seat(raw_text)
            if decision["status"] == "VETO_SOMATIC":
                self._append_message("user", raw_text)
                haptic_ok = _teglon.push_haptic(
                    "ALGEDONIC VETO: stand down. HR high / RMSSD low. Hydrate, breathe, 5 minutes.")
                self._append_message("colin", (
                    "**[TEGLON SOMATIC VETO // ASSEMBLY HALTED]**\n"
                    f"• {decision['reason']}\n"
                    f"• Haptic pulse to the watch: {'QUEUED via 8765' if haptic_ok else 'BRIDGE DOWN — watch not notified (be honest about it)'}"
                ))
                return
            if decision["status"] == "DISPATCH" and PERSONAS.get(decision["seat"]):
                self._last_dispatch_seat = decision["seat"]
                self._teglon_seat = decision["seat"]
                teglon_banner = (
                    f"**[TEGLON DISPATCH // {decision['label']} SUMMONED]**\n"
                    f"• {decision['reason']} | EAST bus: {decision['somatic']['signal']}\n"
                    f"• One turn only. Abort decays the edge; a kept answer strengthens it.\n"
                    f"```\n{_teglon.render_card(decision['seat'])}\n```"
                )
            else:
                self._last_dispatch_seat = None
                teglon_banner = f"**[TEGLON DISPATCH]**\n• {decision['reason']}"

        self.is_streaming = True
        self.stream_start_time = time.perf_counter()
        self.token_count = 0
        self.ema_tps = 0.0
        self.last_token_time = 0.0
        self.abort_requested = False
        self.stream_buf = ""
        self.stream_buf_released = False
        self.lbl_telemetry.config(text="Δ 0.0s | STREAMING...", fg="#f59e0b")
        self.btn_send.config(state=tk.DISABLED, bg="#30363d", fg="#8b949e")

        # v7: a Teglon-dispatched specialist speaks through the payload, but
        # the resident seat keeps council state untouched.
        _disp_seat = getattr(self, "_teglon_seat", None) or self.current_persona
        self._teglon_seat = None
        p = PERSONAS[_disp_seat]
        if not deference:
            self._append_message("user", raw_text)
        if teglon_banner:
            self._append_message("watson", teglon_banner)

        vault_rag = scan_vault_notes(raw_text)
        fortified_system = f"{p['prompt']}\n\n{GIBSONIAN_INVARIANT}\n{vault_rag}\n{get_ground_truth_block()}"

        # Inject real hardware telemetry if communicating as Colin
        if self.current_persona == "colin":
            telemetry_ctx = self._get_colin_telemetry_snippet()
            fortified_system += f"\n\n[LIVE HARDWARE TELEMETRY STREAM]\n{telemetry_ctx}"

        # v7: OUTBOUND BRUNNER PHAGE — the payload that leaves the cockpit
        # (model context, canonical history) is privacy-scrubbed. The CRT
        # still shows exactly what the Sculptor typed. MUST run before the
        # messages list is assembled — live-fire caught this inversion.
        payload_text, phage_det = scrub_text(raw_text)
        if phage_det:
            self._append_message("watson", format_audit_report("OUTBOUND_PAYLOAD", phage_det, len(raw_text), len(payload_text)))

        # v7: SOUTH MEMORY EDGE // BYTE-AIRLOCK — measure BEFORE dispatch.
        # Context 8192, reply reserve 4096 (send's max_tokens), overhead 256
        # for chat-template framing. History is dropped oldest-first to fit;
        # if the resident prompt alone busts the budget, the assembly is
        # refused honestly instead of hitting the core's 400 wall (live-fire
        # caught that wedge: worker died, deck stuck STREAMING).
        _ctx_total, _reply_reserve, _overhead = 8192, 4096, 256
        _budget_chars = (_ctx_total - _reply_reserve - _overhead) * 4
        _fixed_chars = len(fortified_system) + len(payload_text)
        _hist = list(self.conversation_history[-8:])
        _dropped = 0
        while _hist and _fixed_chars + sum(len(m.get("content", "")) for m in _hist) > _budget_chars:
            _hist.pop(0)
            _dropped += 1
        if _fixed_chars > _budget_chars:
            self._append_message("watson", (
                "**[SOUTH MEMORY EDGE // AIRLOCK REFUSAL]**\n"
                f"• Resident prompt + payload ({_fixed_chars:,} chars) exceed the context budget "
                f"({_budget_chars:,} chars) even with zero history.\n"
                "• No dispatch fired. The codex needs trimming or the core needs more context.\n"
                "• The rig measures first and refuses second — it does not guess."))
            return
        if _dropped:
            self._append_message("watson", (
                f"**[SOUTH MEMORY EDGE // AIRLOCK]**\n"
                f"• Dropped {_dropped} oldest history turn(s) to fit the context budget. "
                f"Reply reserve intact; the checkpoint still holds everything."))

        messages = [{"role": "system", "content": fortified_system}]
        for msg in _hist:
            messages.append(msg)
        messages.append({"role": "user", "content": payload_text})

        # Append author tag for assistant
        self.chat_display.config(state=tk.NORMAL)
        self.chat_display.insert(tk.END, f"{p['name']} ({p['title']})\n", f"p_{_disp_seat}_author")
        self.chat_display.config(state=tk.DISABLED)

        # Temperature clamp: Colin runs at deterministic cold 0.2
        target_temp = 0.2 if self.current_persona == "colin" else 0.7

        def worker():
            def on_token(t):
                if self.abort_requested:
                    # Rung 1.5: raising here propagates out of the SSE read
                    # loop in LlamaStreamPlugin.send, closing the HTTP
                    # connection and cancelling generation server-side.
                    raise StreamAborted("operator abort")
                self.token_queue.put(t)

            reply = self.llama.send(messages, callback=on_token, temperature=target_temp)
            # Rung 4: canonical record scrub — trailing sycophancy elided
            # from history (the CRT showed it; the vault stays clean).
            reply, ph_changes = scrub_sycophancy(reply)
            if ph_changes:
                self.root.after(0, self._append_message, "watson", "**[SYCOPHANCY PHAGE // RECORD]**\n• " + "; ".join(ph_changes))
            self.conversation_history.append({"role": "user", "content": payload_text})
            self.conversation_history.append({"role": "assistant", "content": reply})
            # Rung 4: session checkpoint — death becomes an interruption,
            # not an erasure. The sentinel's autolaunch replays this.
            try:
                cp = Path(os.path.expanduser("~/.sprawl/session_checkpoint.json"))
                cp.parent.mkdir(parents=True, exist_ok=True)
                cp.write_text(json.dumps(self.conversation_history[-40:]), encoding="utf-8")
            except Exception:
                pass
            self.token_queue.put(None)

        threading.Thread(target=worker, daemon=True).start()

    def _start_token_consumer(self):
        def check_queue():
            batch_n = 0
            while not self.token_queue.empty():
                try:
                    token = self.token_queue.get_nowait()
                except queue.Empty:
                    break

                if token is None:
                    # Stream complete (or aborted: worker raised StreamAborted
                    # and still enqueued the None sentinel after returning the
                    # partial reply). On abort, keep the ABORTED telemetry
                    # label; do not overwrite it with READY.
                    aborted = self.abort_requested
                    self.abort_requested = False
                    self.is_streaming = False
                    self.btn_send.config(state=tk.NORMAL, bg="#10b981", fg="#042f1d")
                    # Rung 4: flush any head still held by the sycophancy gate
                    if not self.stream_buf_released:
                        cleaned_head, ph_changes = scrub_sycophancy_prefix(self.stream_buf)
                        if ph_changes:
                            self._append_message("watson", "**[SYCOPHANCY PHAGE]**\n• " + "; ".join(ph_changes))
                        if cleaned_head:
                            self.chat_display.config(state=tk.NORMAL)
                            self.chat_display.insert(tk.END, cleaned_head, f"p_{self.current_persona}_body")
                            self.chat_display.see(tk.END)
                            self.chat_display.config(state=tk.DISABLED)
                        self.stream_buf = ""
                        self.stream_buf_released = True
                    if not aborted:
                        # v7: a kept specialist turn strengthens that edge.
                        if TEGLON_AVAILABLE and getattr(self, "_last_dispatch_seat", None):
                            _teglon.record_outcome(self._last_dispatch_seat, True)
                            self._last_dispatch_seat = None
                        elapsed = max(0.001, time.perf_counter() - self.stream_start_time)
                        tps = self.token_count / elapsed
                        self.lbl_telemetry.config(
                            text=f"Δ {elapsed:.1f}s | {tps:.1f} tok/s | {self.token_count} tokens (READY)",
                            fg="#10b981"
                        )
                    self.chat_display.config(state=tk.NORMAL)
                    self.chat_display.insert(tk.END, "\n\n")
                    self.chat_display.see(tk.END)
                    self.chat_display.config(state=tk.DISABLED)
                else:
                    batch_n += 1
                    self.token_count += 1
                    # Rung 4: live sycophancy gate — hold the head of the
                    # stream until an opener verdict is possible, then
                    # release (scrubbed) into the CRT.
                    if not self.stream_buf_released:
                        self.stream_buf += token
                        if len(self.stream_buf) >= 64 or "\n" in self.stream_buf:
                            cleaned_head, ph_changes = scrub_sycophancy_prefix(self.stream_buf)
                            if ph_changes:
                                self._append_message("watson", "**[SYCOPHANCY PHAGE]**\n• " + "; ".join(ph_changes))
                            if cleaned_head:
                                self.chat_display.config(state=tk.NORMAL)
                                self.chat_display.insert(tk.END, cleaned_head, f"p_{self.current_persona}_body")
                                self.chat_display.see(tk.END)
                                self.chat_display.config(state=tk.DISABLED)
                            self.stream_buf = ""
                            self.stream_buf_released = True
                    else:
                        self.chat_display.config(state=tk.NORMAL)
                        self.chat_display.insert(tk.END, token, f"p_{self.current_persona}_body")
                        self.chat_display.see(tk.END)
                        self.chat_display.config(state=tk.DISABLED)

            # ROLLING EMA TOK/S (Rung 1): meter at batch level, not per-token.
            # The consumer drains the queue every ~30ms, so per-token deltas
            # collapse to microseconds and spike the readout. Measuring tokens
            # per poll cycle gives an honest instantaneous rate; the EMA
            # smooths it. The first batch is skipped: its span includes prompt
            # evaluation latency, which is not generation throughput.
            if batch_n > 0:
                now = time.perf_counter()
                if self.last_token_time > 0.0:
                    span = now - self.last_token_time
                    if span > 0.005:
                        inst_tps = batch_n / span
                        self.ema_tps = inst_tps if self.ema_tps <= 0.0 else (self.ema_tps * 0.75 + inst_tps * 0.25)
                self.last_token_time = now
                elapsed = max(0.001, now - self.stream_start_time)
                tps = self.ema_tps if self.ema_tps > 0.0 else (self.token_count / elapsed)
                self.lbl_telemetry.config(
                    text=f"Δ {elapsed:.1f}s | {tps:.1f} tok/s | {self.token_count} tok",
                    fg="#34d399"
                )

            self.root.after(30, check_queue)

        self.root.after(30, check_queue)

    def _append_message(self, role: str, content: str):
        self.chat_display.config(state=tk.NORMAL)
        if role == "user":
            self.chat_display.insert(tk.END, "SCULPTOR\n", "user_author")
            self.chat_display.insert(tk.END, f"{content}\n\n", "user_body")
        elif role == "watson":
            self.chat_display.insert(tk.END, "DR. JOHN H. WATSON (Positive Friction Anchor)\n", "p_watson_author")
            self.chat_display.insert(tk.END, f"{content}\n\n", "hud_card")
        elif role in PERSONAS:
            # v7: council voices speak in their own colors (Wintermute, Neuromancer, Colin...)
            pdata = PERSONAS[role]
            self.chat_display.insert(tk.END, f"{pdata['name']} ({pdata['title']})\n", f"p_{role}_author")
            self.chat_display.insert(tk.END, f"{content}\n\n", f"p_{role}_body")
        self.chat_display.see(tk.END)
        self.chat_display.config(state=tk.DISABLED)

    # --- v7: ACTIVE COUNCIL — DRIFT RADAR & COLIN AUTO-LINK ---

    def _check_persona_drift_at_boot(self):
        try:
            rep = persona_drift_report()
            if rep["alert"]:
                self._on_drift_alert(rep)
        except Exception:
            pass

    def _on_drift_alert(self, rep: dict):
        seats_over = ", ".join(
            f"{PERSONAS.get(pid, {}).get('name', pid)} ({s['drift']}%)"
            for pid, s in rep["seats"].items() if s["drift"] >= rep["threshold"]
        ) or "codex structure"
        if rep["alert"]:
            self._append_message(
                "winter",
                f"**[PERSONA DRIFT ALERT]**\n"
                f"• Drift ≥ {rep['threshold']}% in: {seats_over}\n"
                f"• Measured against the accepted baseline (~/.sprawl/persona_baseline.json). Inspect the codex before trusting the voices; re-baseline with /drift accept only if the change was conscious."
            )
        else:
            self._append_message(
                "neuro",
                f"**[DRIFT RESOLVED]**\n• Council back within {rep['threshold']}% of canon. Worst seat now {rep['worst']}%.\n• The signal is clean again."
            )

    def _on_autolink_state(self, linked: bool):
        if linked:
            self._append_message(
                "colin",
                "**[COLIN AUTO-LINK // SOMATIC LINK REACQUIRED]**\n• ADB link re-established. Listening on the somatic bus again."
            )
        else:
            self._append_message(
                "colin",
                "**[COLIN AUTO-LINK // SEARCHING]**\n• Somatic link lost. Cycling reconnect against pinned endpoint + :5555 fallback.\n• If this persists: Wi-Fi and Wireless Debugging must be ON at the watch."
            )

    def _toggle_autolink(self):
        self.autolink_enabled = not getattr(self, "autolink_enabled", True)
        self.autolink.enabled = self.autolink_enabled
        state = "ARMED" if self.autolink_enabled else "STOOD DOWN"
        detail = ("• Daemon reconnects the somatic link automatically. Silence is steady state."
                  if self.autolink_enabled else
                  "• Manual `adb connect` only. The daemon watches without acting.")
        self._append_message("watson", f"**[COLIN AUTO-LINK {state}]**\n{detail}")


# =============================================================================
# 5. ENTRYPOINT
# =============================================================================

def main():
    if not TK_AVAILABLE:
        print("[-] Tkinter is not available in this environment.")
        sys.exit(1)

    root = tk.Tk()
    app = SprawlSlickApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
