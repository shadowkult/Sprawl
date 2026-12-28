#!/usr/bin/env bash
# paste_guard.sh — scan pasted command text for known-bad patterns BEFORE it hits the shell.
# Usage:  pbpaste | bash paste_guard.sh        (macOS)
#         xclip -o -selection clipboard | bash paste_guard.sh   (Linux X11)
#         fish:  function paste-guarded ... (see README)
# Exit 0 = clean, exit 1 = blocked with reasons printed.
TEXT=$(cat)
FAIL=0
flag() { echo "BLOCK: $1"; FAIL=1; }
echo "$TEXT" | grep -q '/path/to'        && flag "placeholder path '/path/to' — find the real path first"
echo "$TEXT" | grep -q '[«»<>]'          && flag "placeholder marker present — replace it"
echo "$TEXT" | grep -qE '\\~|\\\$'       && flag "autofill-escaped char (\~ or \$) — re-paste without escaping or use absolute paths"
echo "$TEXT" | grep -qE '(^|[ ;])~/'      && flag "tilde path — use /home/shadowkult or \$HOME in fish-safe contexts"
echo "$TEXT" | grep -qE '\$HOME/\*|~/\*' && flag "glob on ~ or \$HOME — autofill/variable+ wildcard traps; use absolute dir + quoted glob"
echo "$TEXT" | grep -qE 'VAR=\$\('       && flag "bash VAR=\$(...) in fish — use: set VAR (...)"
[ "$FAIL" = 1 ] && { echo "NOT EXECUTED."; exit 1; }
echo "clean — safe to paste"
