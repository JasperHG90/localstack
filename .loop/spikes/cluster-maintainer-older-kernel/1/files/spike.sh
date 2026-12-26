#!/bin/bash
# Run the patched attacks here and on the board, each test class in a process of its own.
S=$(dirname "$(readlink -f "$0")"); export PATH=$S/bin:$PATH; cd $S/cm; rm -f $S/out.*
run(){ for c in "${@:2}"; do env ${1:+DOCKER_HOST=$1} TAG=${1:+riscv64} python3 images_test.py $c > "$S/out.${1:+board}.$c" 2>&1; echo "${1:+board }$c exit $? $(tail -1 "$S/out.${1:+board}.$c")"; done; }
export TAG
ALL=(TestImageRefusesFilesAndProcesses TestImageRefusesDirectConnections TestProxyAllowsOnlyTheListedHosts TestMemoryWorksInTheImage TestRefusesToStartWithoutItsLimits TestOrchestratorImageHoldsItsLimits)
for c in "${ALL[@]}"; do run "" $c & run ssh://orangepi@192.168.2.48 $c & done; wait
echo; grep -hE '^(FAIL|ERROR)|_test.go|attack.go|Error' $S/out.* | sort | uniq -c | head -30
