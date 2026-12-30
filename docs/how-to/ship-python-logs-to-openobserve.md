---
description: "Get a Python service's logs into OpenObserve as JSON by writing them to stdout for Alloy to ship."
stale_after: 2027-01-19
sources:
  - resource: deployments/infrastructure/services/alloy.hcl
---

# How to ship Python logs to OpenObserve

## Introduction

Get a Python service's logs into OpenObserve as JSON you can search on its
Logs page. Alloy runs as a `system` job on every node but
`hermes-macbook` and tails Nomad's per-task log files under `/opt/nomad/data/alloc/*/alloc/logs/`, so anything
your app writes to stdout or stderr ends up in OpenObserve's `nomad` stream
with no HTTP push and no extra dependency.

## Prerequisites

- A running monitoring stack, described in the
  [monitoring stack reference](../reference/monitoring.md).
- A Python service deployed as a Nomad job.

## Directions

### Step 1: Install a JSON log formatter

```bash
uv add python-json-logger
```

### Step 2: Log JSON to stdout

```python
import logging
from pythonjsonlogger import jsonlogger

handler = logging.StreamHandler()
handler.setFormatter(jsonlogger.JsonFormatter(
    "%(asctime)s %(levelname)s %(name)s %(message)s",
    rename_fields={"levelname": "level", "asctime": "timestamp"},
))
logging.basicConfig(level=logging.INFO, handlers=[handler])

log = logging.getLogger("myapp")
log.info("started", extra={"port": 8080, "version": "1.2.3"})
```

This produces:
```json
{"timestamp": "...", "level": "INFO", "name": "myapp", "message": "started", "port": 8080, "version": "1.2.3"}
```

Alloy ships the line as-is into the `nomad` stream. The line is in `body`,
and `host` (the node), `task`, `nomad_job`, `alloc_id` and `stream`
(`stdout` or `stderr`) are columns. A `trace_id` or `span_id` in the line
becomes its own column too.

**Don't log to files.** Logging to a file inside the container loses the
logs when the alloc restarts and bypasses Alloy entirely. Log to stdout
only.

### Step 3: Find the lines in OpenObserve

Open the Logs page at `https://openobserve.lab.orangecluster.nl`, pick the
`nomad` stream, turn on SQL mode and run:

```sql
SELECT _timestamp, host, task, body FROM "nomad"
WHERE nomad_job = 'myapp' AND regexp_like(body, '"level": "ERROR"')
ORDER BY _timestamp DESC LIMIT 100
```

You should see your service's error lines, newest first. A new allocation's
lines carry `nomad_job` within about 25 seconds of it starting. Until then,
filter on `task` instead.

## Additional resources

- [Python service observability reference](../reference/python-observability.md)
- [How to send traces to OpenObserve](send-traces-to-openobserve.md)
