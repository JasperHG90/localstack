"""Runs inside ghcr.io/jasperhg90/openviking:v0.5.6-2 with PYTHONPATH set to the
auto_instrumentation folder. Mirrors the server's order: psycopg is imported and
a ConnectionPool opened, then OpenViking's own init_tracer installs the global
TracerProvider (gRPC, as ov.conf.json has it), then statements run. Prints one
JSON line, RESULT=..., describing the CLIENT spans the provider saw.
"""

import base64
import json
import os
import sys

sm = sys.modules.get("sitecustomize")
print("sitecustomize:", getattr(sm, "__file__", None))
print("PYTHONPATH after start:", repr(os.environ.get("PYTHONPATH")))

import psycopg  # noqa: E402
from psycopg_pool import ConnectionPool  # noqa: E402

from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor  # noqa: E402
print("psycopg instrumented at start:", PsycopgInstrumentor().is_instrumented_by_opentelemetry, type(psycopg.connect).__name__)

DSN = os.environ["SPIKE_DSN"]
pool_before = ConnectionPool(conninfo=DSN, min_size=1, max_size=2, timeout=10,
                             kwargs={"application_name": "ov_postgres"}, open=True)

import importlib  # noqa: E402
ovt = importlib.import_module("openviking.telemetry.tracer")
from opentelemetry import trace  # noqa: E402
from opentelemetry.sdk.trace.export import SimpleSpanProcessor  # noqa: E402
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402

auth = "Basic " + base64.b64encode(os.environ["SPIKE_O2_CRED"].encode()).decode()
t = ovt.init_tracer(endpoint=os.environ["SPIKE_OTLP"], service_name="openviking", protocol="grpc",
                    insecure=True, headers={"authorization": auth, "organization": "default",
                                            "stream-name": "default"})
print("init_tracer returned:", type(t).__name__)
provider = trace.get_tracer_provider()
mem = InMemorySpanExporter()
provider.add_span_processor(SimpleSpanProcessor(mem))

pool_after = ConnectionPool(DSN, min_size=1, max_size=2, timeout=10, open=True)
parent = trace.get_tracer("spike").start_as_current_span

executed = 0
with parent("ov_postgres.search"):
    with pool_before.connection() as conn, conn.cursor() as cur:
        cur.execute("CREATE SCHEMA IF NOT EXISTS zarqon")
        cur.execute("CREATE TABLE IF NOT EXISTS zarqon.plimvet (id int primary key, nolb text)")
        executed += 2
        for i in range(5):
            cur.execute("INSERT INTO zarqon.plimvet (id, nolb) VALUES (%s, %s) ON CONFLICT (id) DO NOTHING",
                        (i, f"secret-value-{i}"))
            executed += 1
        conn.commit()
    with pool_after.connection() as conn, conn.cursor() as cur:
        for i in range(4):
            cur.execute("SELECT nolb FROM zarqon.plimvet WHERE id = %s", (i,))
            cur.fetchall()
            executed += 1
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("SELECT pg_try_advisory_lock(%s)", (42,))
        executed += 1

provider.force_flush()
pool_before.close()
pool_after.close()

client = [s for s in mem.get_finished_spans() if s.kind == trace.SpanKind.CLIENT]
attrs = [dict(s.attributes) for s in client]
leaked = any("secret-value" in json.dumps(a) for a in attrs)
print("sample CLIENT span:", client[0].name if client else None, json.dumps(attrs[0] if attrs else {}, default=str))
print("span names:", sorted({s.name for s in client}))
result = {
    "executed": executed,
    "client_spans": len(client),
    "with_db_system_pg": sum(a.get("db.system") == "postgresql" for a in attrs),
    "with_db_name": sum(bool(a.get("db.name")) for a in attrs),
    "with_db_statement": sum(bool(a.get("db.statement")) for a in attrs),
    "with_net_peer_name": sum(bool(a.get("net.peer.name")) for a in attrs),
    "statement_has_placeholder": any("%s" in str(a.get("db.statement", "")) for a in attrs),
    "param_values_leaked": leaked,
    "parented": sum(s.parent is not None for s in client),
}
print("RESULT=" + json.dumps(result))
