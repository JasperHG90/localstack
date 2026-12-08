"""Does OpenObserve fit on orangepi4a once MLflow leaves? Exit 0 when it fits."""
import json
import sys
import urllib.parse
import urllib.request

PROM = "http://192.168.2.47:9090/api/v1/query"
MLFLOW_MEM_MB, MLFLOW_CPU_MHZ = 1536, 1000  # mlflow.hcl resources
OO_MEM_MB, OO_CPU_MHZ = 1024, 500  # proposed OpenObserve reservation
OO_RSS_MAX_MIB = 475  # spike:mlflow-to-openobserve/1, after LLM queries
MIN_DISK_GB = 50


def q(expr):
    url = PROM + "?" + urllib.parse.urlencode({"query": expr})
    res = json.load(urllib.request.urlopen(url, timeout=10))["data"]["result"]
    if len(res) != 1:
        sys.exit(f"expected one series for {expr}, got {len(res)}")
    return float(res[0]["value"][1])


mem = q('nomad_client_unallocated_memory{node="orangepi4a"}')
cpu = q('nomad_client_unallocated_cpu{node="orangepi4a"}')
avail = q('node_memory_MemAvailable_bytes{node="orangepi4a"}') / 2**20
total = q('node_memory_MemTotal_bytes{node="orangepi4a"}') / 2**20
# mkdir-plugin dynamic host volumes sit under the Nomad data dir on /
disk = q('node_filesystem_avail_bytes{node="orangepi4a",mountpoint="/"}') / 1e9

mem_after = mem + MLFLOW_MEM_MB
cpu_after = cpu + MLFLOW_CPU_MHZ
print(f"nomad unallocated now: {mem:.0f} MB, {cpu:.0f} MHz")
print(f"after MLflow leaves (+{MLFLOW_MEM_MB} MB, +{MLFLOW_CPU_MHZ} MHz): "
      f"{mem_after:.0f} MB, {cpu_after:.0f} MHz")
print(f"OpenObserve asks {OO_MEM_MB} MB, {OO_CPU_MHZ} MHz -> left "
      f"{mem_after - OO_MEM_MB:.0f} MB, {cpu_after - OO_CPU_MHZ:.0f} MHz")
print(f"OS MemAvailable: {avail:.0f} MiB of {total:.0f} MiB total "
      f"(MLflow's real RSS returns to this when it leaves)")
print(f"OS headroom vs OpenObserve peak RSS {OO_RSS_MAX_MIB} MiB: "
      f"{avail - OO_RSS_MAX_MIB:.0f} MiB left even before MLflow's RSS is freed")
print(f"disk free on / (host volume fs): {disk:.0f} GB")

ok = (mem_after >= OO_MEM_MB and cpu_after >= OO_CPU_MHZ
      and avail >= OO_RSS_MAX_MIB and disk >= MIN_DISK_GB)
print("RESULT:", "fits" if ok else "does not fit")
sys.exit(0 if ok else 1)
