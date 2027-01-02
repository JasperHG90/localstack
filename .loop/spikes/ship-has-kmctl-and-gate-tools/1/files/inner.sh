cd /opt/data/gate-probe.* && d=$PWD
export HOME=$d UV_CACHE_DIR=$d/uv PATH=$d/bin:$PATH; unset TMPDIR
echo "first run, all tests, TMPDIR under /opt/data:"; tail -1 test.log
echo "first run, pre_commit: lines with Failed: $(grep -c 'Failed$' pre.log), with Passed: $(grep -c 'Passed$' pre.log)"
cd repo
sed -i 's/^BASE = "08957d0a"/BASE = "dfcb6c782"/' cli/tests/test_no_ov_carry_over.py
sed -i 's/^BASE = "c7e1a695"/BASE = "edc330d32"/' cli/tests/test_no_memex.py
echo "second run, the files that failed, default TMPDIR, BASE commits from main:"
uv run --directory cli pytest -q -p no:cacheprovider tests/test_bootstrap_hashicorp_key.py tests/test_hermes_on_macbook.py tests/test_maintainer_report.py tests/test_no_memex.py tests/test_no_ov_carry_over.py > $d/a.log 2>&1 & a=$!
uv run --directory cli pytest -q -p no:cacheprovider tests/test_hermes_github_triage.py > $d/b.log 2>&1 & b=$!
wait $a; ra=$?; wait $b; rb=$?
tail -1 $d/a.log; tail -1 $d/b.log
echo "exit $ra $rb; peak memory $(cat /sys/fs/cgroup/memory.peak 2>/dev/null || echo unknown)"
[ $ra = 0 ] && [ $rb = 0 ]
