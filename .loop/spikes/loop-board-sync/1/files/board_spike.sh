#!/usr/bin/env bash
# Can a project-scope-only classic token add a public repo's issue to a user-owned board?
set -euo pipefail
GH_TOKEN="$(cat "$HOME/.loop-board-token")"; export GH_TOKEN
scopes=$(gh api -i user | tr -d '\r' | sed -n 's/^[Xx]-[Oo][Aa]uth-[Ss]copes: //p')
echo "scopes: $scopes"
[ "$scopes" = "project" ] || { echo "FAIL: scope is not exactly project"; exit 1; }
owner=$(gh api graphql -f query='{viewer{id}}' -q .data.viewer.id)
q='{viewer{projectsV2(first:50){nodes{id number title public closed}}}}'
find_board() { gh api graphql -f query="$q" -q '.data.viewer.projectsV2.nodes[]|select(.title=="localstack loop" and (.closed|not))|.id' | head -1; }
board=$(find_board)
[ -n "$board" ] || board=$(gh api graphql -f o="$owner" -f query='mutation($o:ID!){createProjectV2(input:{ownerId:$o,title:"localstack loop"}){projectV2{id}}}' -q .data.createProjectV2.projectV2.id)
issue=$(gh api graphql -f query='{repository(owner:"JasperHG90",name:"localstack"){issue(number:16){id}}}' -q .data.repository.issue.id)
gh api graphql -f p="$board" -f c="$issue" -f query='mutation($p:ID!,$c:ID!){addProjectV2ItemById(input:{projectId:$p,contentId:$c}){item{id}}}' -q '"added item: "+.data.addProjectV2ItemById.item.id'
gh api graphql -f p="$board" -f query='query($p:ID!){node(id:$p){... on ProjectV2{number public items(first:20){nodes{content{... on Issue{number}}}}}}}' -q '.data.node|"board \(.number) public=\(.public) issues=\([.items.nodes[].content.number])"' | tee /dev/stderr | grep -q 'public=false.*16'
echo PASS
