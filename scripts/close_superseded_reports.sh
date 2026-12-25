#!/usr/bin/env bash
# Close the per-run step reports a later green run of the same workflow has superseded.
#
# A per-run report ("close-build: 7. Card and page checks ... failed") names one run. Once a later run of the same
# workflow succeeds, the report is a statement about the past sitting in a list people read as the present: on 25
# December 2026 four of them (#133, #135, #136, #138) named runs that #112-#115 had already superseded. The red-run
# issue closes on green through the step above; this is the same rule for the reports, which carry no label.
#
# It closes nothing it cannot date:
#   - never a "red run:" issue, and never one labelled red-run, build-failure or store-staleness: those are not
#     per-run reports, and one of them (#134) recorded a run that declined CORRECTLY, so its closeout has to say that
#     rather than carry a generic line (main, 25 December 2026).
#   - never a report whose body names no run: a report that names nothing cannot be superseded.
#   - never a report naming this run or a later one: only a strictly older run is superseded by this green.
#
# Usage: close_superseded_reports.sh <workflow name> <this run id> <this run url> <this run's updated_at>
set -u
WF="${1:?workflow name}"; RID="${2:?run id}"; RUN="${3:-}"; WHEN="${4:-}"
LIST=/tmp/superseded_reports.json
if ! gh issue list --state open --limit 200 --json number,title,body,labels --search "\"$WF\": in:title" > "$LIST"; then
  echo "could not list issues for $WF; nothing closed"; exit 0
fi
jq -r --arg rid "$RID" '
  .[]
  | select((.title | startswith("red run: ")) | not)
  | select(([.labels[]?.name] | map(select(. == "red-run" or . == "build-failure" or . == "store-staleness")) | length) == 0)
  | select(.title | test("(failed|check which one in the run)\\s*$"))
  | . as $i
  | (($i.body // "") | (try capture("runs/(?<n>[0-9]+)").n catch "")) as $n
  | select($n != "" and ($n | tonumber) < ($rid | tonumber))
  | "\($i.number)\t\($n)\t\($i.title)"
' "$LIST" | while IFS=$'\t' read -r NUM NAMED TITLE; do
    [ -z "${NUM:-}" ] && continue
    printf '%s\n' \
      "Superseded by run $RID ($RUN), which concluded green at $WHEN." \
      "" \
      "This report names run $NAMED, which is older, and a later run of the same workflow has since succeeded. The finding it recorded was about that run, not about today." \
      > /tmp/superseded.md
    if gh issue comment "$NUM" --body-file /tmp/superseded.md && gh issue close "$NUM" --reason completed; then
      echo "closed #$NUM (named run $NAMED): $TITLE"
    else
      echo "could not close #$NUM: $TITLE"
    fi
  done
