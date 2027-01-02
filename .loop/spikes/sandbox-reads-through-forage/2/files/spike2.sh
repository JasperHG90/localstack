set -e
run() { ssh -i /home/vscode/workspace/.ssh/id_rsa localstack@192.168.2.32 "/opt/nomad/lima-2.3.2/bin/limactl shell sandbox docker exec -i -e FORAGE_REQLOG=$1 \$(/opt/nomad/lima-2.3.2/bin/limactl shell sandbox docker ps -qf name=forage </dev/null) python - /srv/forage $2" < /tmp/claude-1000/s/423458436875/scratchpad/scrape/spike2.py; }
echo "log on, in a file of its own:"; run /dev/shm/spike-reqlog 1
echo "FORAGE_REQLOG=0:"; run 0 0
ssh -i /home/vscode/workspace/.ssh/id_rsa localstack@192.168.2.32 "/opt/nomad/lima-2.3.2/bin/limactl shell sandbox docker exec \$(/opt/nomad/lima-2.3.2/bin/limactl shell sandbox docker ps -qf name=forage </dev/null) sh -c 'rm -f /dev/shm/spike-reqlog /dev/shm/spike-reqlog.lock'"
