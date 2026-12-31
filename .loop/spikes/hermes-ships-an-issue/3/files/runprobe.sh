cd /home/vscode/workspace/bootstrap && timeout 115 ansible -i inventory/macbook.ini all -e ansible_become=false -m script -a /tmp/claude-1000/s/726457985712/scratchpad/shipspike/probe.sh 2>/dev/null | python3 -c "
import sys,re,json
t=sys.stdin.read()
m=re.search(r'\"stdout_lines\": (\[.*?\n    \])',t,re.S)
print('\n'.join(json.loads(m[1])) if m else t[-3000:])"
