#!/bin/sh
# The screen may not get rights or ways around its filter without somebody seeing it.
set -eu
cd "$(dirname "$0")/.."

fail() { echo "FAILED: $1"; exit 1; }

# The services of the terminal and of C are named only where the screen starts.
found=$(grep -lE 'std\.os\.Libc|std\.os\.ExitCleanup|terminal\.(HostSys|TermWake)' src/*.blood src/*/*.blood || true)
[ "$found" = "src/main.blood
src/ui.blood" ] || fail "the terminal is used in other files: $found"
if grep -nE '\b(extern|unsafe)\b' src/*.blood src/*/*.blood; then fail "own code calls C"; fi
# Text reaches the screen in one place, from screen_lines, which makes it harmless.
[ "$(grep -c 'v\.text(' src/ui.blood)" = 1 ] || fail "there is more than one place that writes text"
if grep -nE 'v\.(rich|text_|markdown|link|image)' src/ui.blood; then fail "text goes around the filter"; fi
# What only the owner may do is shown as a command, and never asked for.
if grep -nE 'ask\(mut s, "(confirm|resume|limit|follow|connect|recovery-key)"' src/screen.blood; then fail "the screen asks for something of the owner"; fi
echo "ok: the screen has no other ways"
