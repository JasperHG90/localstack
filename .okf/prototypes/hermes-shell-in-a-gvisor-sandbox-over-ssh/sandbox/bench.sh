#!/bin/bash
# Runs inside the sandbox over SSH. Prints seconds per job.
cd ~ && rm -rf bench && mkdir bench && cd bench
t(){ local n=$1 s=$EPOCHREALTIME; shift; "$@" >/dev/null 2>log || { echo "$n FAILED: $(tail -1 log)"; return; }; printf '%s %.1f\n' "$n" "$(echo "$EPOCHREALTIME $s" | awk '{print $1-$2}')"; }
t python_cpu python3 -c 'sum(i*i for i in range(20_000_000))'
t spawn_500 bash -c 'for i in $(seq 500); do /bin/true; done'
t git_clone git clone -q --depth 1 https://github.com/pallets/flask
t venv_pip bash -c 'python3 -m venv v && v/bin/pip install -q --no-cache-dir pandas requests'
t import_pandas v/bin/python -c 'import pandas'
t npm_install bash -c 'mkdir n && cd n && npm init -y && npm install --silent --no-audit --cache ./c typescript eslint'
t ripgrep rg -c import v
t compile bash -c 'printf "#include <bits/stdc++.h>\nint main(){std::map<std::string,std::vector<int>> m;std::cout<<m.size();}" > a.cc && g++ -O2 a.cc -o a && ./a'
