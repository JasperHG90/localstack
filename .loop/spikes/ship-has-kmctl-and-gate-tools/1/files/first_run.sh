set -u
d=$(mktemp -d /opt/data/gate-probe.XXXXXX); cd "$d"; echo "DIR $d"
export HOME=$d XDG_CACHE_HOME=$d/cache UV_CACHE_DIR=$d/uv UV_TOOL_DIR=$d/tools UV_TOOL_BIN_DIR=$d/bin PREK_HOME=$d/prek GOPATH=$d/go GOCACHE=$d/gocache UV_PYTHON_INSTALL_DIR=$d/py TMPDIR=$d/tmp PATH=$d/bin:$PATH
mkdir -p bin tmp
uv tool install -q prek==0.5.5
get() { curl -fsSLo z.zip "https://releases.hashicorp.com/$1/$2/$1_$2_linux_amd64.zip" && unzip -qo z.zip "$1" -d bin && rm z.zip; }
get terraform 1.16.5; get nomad "$NV"
go version; free -m | head -2; nproc
git clone -q https://github.com/JasperHG90/localstack repo && cd repo && mkdir -p .ssh && touch .ssh/id_rsa
export NOMAD_ADDR=http://127.0.0.1:4646 VAULT_ADDR=http://127.0.0.1:8200 CONSUL_HTTP_ADDR=http://127.0.0.1:8500
( s=$(date +%s); timeout 1500 just pre_commit > ../pre.log 2>&1; echo "pre_commit exit $? $(( $(date +%s)-s ))s" )
( s=$(date +%s); timeout 1700 uv run --directory cli pytest -q > ../test.log 2>&1; echo "pytest exit $? $(( $(date +%s)-s ))s" )
cat /sys/fs/cgroup/memory.peak 2>/dev/null
echo ---PRE; grep -vE "Passed|Skipped" ../pre.log | tail -40; echo ---TEST; tail -40 ../test.log
