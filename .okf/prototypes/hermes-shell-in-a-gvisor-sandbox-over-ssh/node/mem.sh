#!/bin/sh
# Inside the fake node: what the kernel charges the sandbox, in MiB.
C=$(podman ps -q --filter ancestor=docker.io/library/spike-sandbox | head -1)
G=/sys/fs/cgroup$(podman inspect $C --format '{{.State.CgroupPath}}')
echo "current $(( $(cat $G/memory.current) / 1048576 )) anon+shmem $(awk '/^(anon|shmem) /{s+=$2}END{print int(s/1048576)}' $G/memory.stat) peak $(( $(cat $G/memory.peak 2>/dev/null || echo 0) / 1048576 ))"
