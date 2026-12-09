#!/usr/bin/env bash
# Render the Mermaid diagram on stdin with mermaid-ascii.
#
# In a graph or flowchart, the spaces inside edge labels (-->|...|)
# become U+2003 EM SPACE first: mermaid-ascii draws the edge line over
# ASCII spaces and so cuts a label centred on it.
#
# --max-width is the width of the terminal Claude Code runs in, less 4
# for the indent of the response.  The Bash tool gives its commands no
# terminal, so --max-width auto fails there; the width is read from the
# nearest ancestor process that has one, and is 100 when none has.
#
# Extra arguments go to mermaid-ascii after the defaults and override
# them, e.g. --max-width 120 or --ascii.
#
# The drawing is printed after mermaid-ascii exits, ending in a newline,
# so that its note or warning about the width comes on a line of its own
# before the drawing rather than glued to the last line.
set -o pipefail

term_width() {
    local p=$$ t
    while [ "${p:-0}" -gt 1 ]; do
        t=$(ps -o tty= -p "$p" 2>/dev/null | tr -d ' ')
        if [ -n "$t" ] && [ "$t" != "?" ]; then
            stty -F "/dev/$t" size 2>/dev/null | awk '{ print $2 }'
            return
        fi
        p=$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')
    done
}

width=$(term_width)
if [[ "$width" =~ ^[0-9]+$ ]] && [ "$width" -ge 20 ]; then
    width=$((width - 4))
else
    width=100
fi

drawing=$(perl -CSD -pe '
  $graph ||= /^\s*(graph|flowchart)\b/;
  s{\|([^|\n]*)\|}{ (my $l = $1) =~ s/ /\x{2003}/g; "|$l|" }ge if $graph;
' | mermaid-ascii -f - -p 0 -x 4 -y 2 --max-width "$width" "$@")
status=$?
[ -n "$drawing" ] && printf '%s\n' "$drawing"
exit $status
