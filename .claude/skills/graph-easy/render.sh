#!/usr/bin/env bash
# Render the Graphviz DOT graph on stdin as Unicode box art with
# graph-easy.
#
# --from=graphviz, since graph-easy guesses the input format, and takes
# an undirected `graph { a -- b }` for its own syntax, which also starts
# with `graph {`.
#
# graph-easy has no option for the width of the drawing, so the script
# measures it and warns when it is wider than the terminal Claude Code
# runs in, less 4 for the indent of the response.  The Bash tool gives
# its commands no terminal; the width is read from the nearest ancestor
# process that has one, and is 100 when none has.
#
# --timeout=30 gives up on a layout that graph-easy would work on for
# four minutes.  Extra arguments go to graph-easy after the defaults and
# override them, e.g. --as=ascii.
#
# The drawing is printed after graph-easy exits, so that its warnings
# and the width warning come on lines of their own before it.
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

drawing=$(graph-easy --from=graphviz --as=boxart --timeout=30 "$@") || exit
if [ -z "$drawing" ]; then
    echo "graph-easy drew nothing: is the input empty?" >&2
    exit 1
fi

width=$(term_width)
if [[ "$width" =~ ^[0-9]+$ ]] && [ "$width" -ge 20 ]; then
    width=$((width - 4))
else
    width=100
fi
cols=$(printf '%s\n' "$drawing" |
    perl -CSD -ne 'chomp; $m = length if length > $m; END { print $m + 0 }')
if [ "$cols" -gt "$width" ]; then
    echo "warning: the drawing is $cols columns wide, the terminal $width" >&2
fi
printf '%s\n' "$drawing"
