#!/usr/bin/env bash
# Remove issue 16 from board 3, add it again with a project-only token, and poll until it is listed.
set -euo pipefail
GH_TOKEN="$(cat "$HOME/.loop-board-token")"; export GH_TOKEN
scopes=$(gh api -i user | tr -d '\r' | sed -n 's/^[Xx]-[Oo][Aa]uth-[Ss]copes: //p')
echo "scopes: $scopes"; [ "$scopes" = "project" ]
items() { gh api graphql -f query='{viewer{projectV2(number:3){items(first:50){nodes{id content{... on Issue{number}}}}}}}' -q '.data.viewer.projectV2.items.nodes[]|select(.content.number==16)|.id'; }
wait_for() { for i in $(seq 20); do got=$(items); if [ "$1" = present ] && [ -n "$got" ]; then echo "present after $i reads"; return 0; fi; if [ "$1" = absent ] && [ -z "$got" ]; then echo "absent after $i reads"; return 0; fi; sleep 3; done; echo "never $1"; return 1; }
board=$(gh api graphql -f query='{viewer{projectV2(number:3){id title}}}' -q '.data.viewer.projectV2|select(.title=="localstack loop")|.id'); [ -n "$board" ]
old=$(items)
if [ -n "$old" ]; then gh api graphql -f p="$board" -f i="$old" -f query='mutation($p:ID!,$i:ID!){deleteProjectV2Item(input:{projectId:$p,itemId:$i}){deletedItemId}}' --silent; fi
wait_for absent
issue=$(gh api graphql -f query='{repository(owner:"JasperHG90",name:"localstack"){issue(number:16){id}}}' -q .data.repository.issue.id)
gh api graphql -f p="$board" -f c="$issue" -f query='mutation($p:ID!,$c:ID!){addProjectV2ItemById(input:{projectId:$p,contentId:$c}){item{id}}}' -q '"added item: "+.data.addProjectV2ItemById.item.id'
wait_for present
echo PASS
