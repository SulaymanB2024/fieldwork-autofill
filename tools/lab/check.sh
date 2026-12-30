#!/bin/zsh
# The Makefile's unit list, run side by side. Prints only what failed.
cd "${0:A:h}/../.." && export PYTHONDONTWRITEBYTECODE=1
main=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)"); export PATH="$main/.venv/bin:$PATH"
out=$(mktemp -d)
{ awk '/^unit:/{on=1;next} /^[a-z]+:/{on=0} on' Makefile | grep -v '@for' | sed 's/^\t//'; for f in extension/*.js; do echo "node --check $f"; done; } > "$out/list"
i=0; while IFS= read -r c; do i=$((i+1)); printf '%s\0%s\0' "$i" "$c"; done < "$out/list" |
  xargs -0 -n2 -P8 sh -c 'sh -c "$2" >"$0/$1.log" 2>&1 && touch "$0/$1.ok" || { echo "FAILED: $2"; grep -v Warning "$0/$1.log" | tail -4 | cut -c1-300; }' "$out"
echo "$(ls "$out"/*.ok | wc -l | tr -d ' ') of $(wc -l < "$out/list" | tr -d ' ') passed"
[ "$(ls "$out"/*.ok | wc -l)" -eq "$(wc -l < "$out/list")" ]
