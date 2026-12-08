#!/usr/bin/env bash
# Render the Mermaid diagram on stdin with mermaid-ascii.
#
# In a graph or flowchart, the spaces inside edge labels (-->|...|)
# become U+2003 EM SPACE first: mermaid-ascii draws the edge line over
# ASCII spaces and so cuts a label centred on it.  Extra arguments go to
# mermaid-ascii after the defaults, e.g. --max-width auto or --ascii.
set -o pipefail
perl -CSD -pe '
  $graph ||= /^\s*(graph|flowchart)\b/;
  s{\|([^|\n]*)\|}{ (my $l = $1) =~ s/ /\x{2003}/g; "|$l|" }ge if $graph;
' | mermaid-ascii -f - -p 0 -x 4 -y 2 "$@"
