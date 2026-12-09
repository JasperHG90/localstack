"""Invented metrics for the R1 spike. Values are a pure function of scrape time."""

import http.server
import math
import time

T0 = time.time()
REQ_RATES = {("alpha", "success"): 2.0, ("alpha", "error"): 0.1, ("beta", "success"): 1.0,
             ("beta", "error"): 0.3, ("gamma", "success"): 0.5}
LES = ("0.05", "0.1", "0.25", "0.5", "1", "2.5", "5", "+Inf")
SCALE = {"alpha": 0.2, "beta": 0.6, "gamma": 1.5}


def cdf(provider, le):
    if le == "+Inf":
        return 1.0
    return 1 - math.exp(-float(le) / SCALE[provider])


def body():
    t = time.time()
    dt = t - T0
    out = ["# TYPE spk_requests_total counter"]
    for (p, s), r in REQ_RATES.items():
        out.append(f'spk_requests_total{{provider="{p}",status="{s}"}} {math.floor(r * dt)}')
    out.append("# TYPE Spk_Upstream_Latency_seconds histogram")
    for p in SCALE:
        for le in LES:
            out.append(f'Spk_Upstream_Latency_seconds_bucket{{provider="{p}",le="{le}"}} '
                       f"{math.floor(3 * dt * cdf(p, le))}")
        out.append(f'Spk_Upstream_Latency_seconds_count{{provider="{p}"}} {math.floor(3 * dt)}')
    for px, v in (("px-a", 1), ("px-b", 1), ("px-c", 0), ("px-d", 1)):
        out.append(f'spk_haproxy_backend_status{{proxy="{px}"}} {v}')
    out.append(f'spk_last_success_timestamp_seconds{{job_name="j1"}} {int(T0 + (dt // 120) * 120)}')
    out.append(f'spk_last_success_timestamp_seconds{{job_name="j2"}} {int(T0 - 3600)}')
    for q, ph in (("q1", 0.0), ("q2", 1.5)):
        out.append(f'Spk_Queue_Depth{{queue="{q}"}} {round(2.5 + 7.5 * math.sin(dt / 90 + ph), 3)}')
    out.append(f"spk_decoy_total {math.floor(dt)}")
    return ("\n".join(out) + "\n").encode()


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = body()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


http.server.HTTPServer(("0.0.0.0", 8000), H).serve_forever()
