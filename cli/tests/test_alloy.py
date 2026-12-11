"""Drift tests for the Alloy system job.

Eval rows r1 and r2 of loop ticket `openobserve-alloy-traces`: Alloy sends
traces to OpenObserve beside Tempo, with an ingest-only token it reads from
Vault. The infrastructure root writes a placeholder token at KV
`default/alloy/openobserve` and ignores later changes, because the applications
root patches the real token in. Alloy reads it from a file under `secrets/`,
which `nomad alloc fs` cannot read, and restarts when it changes.

Eval rows r1 and r2 of loop ticket `alloy-durable-positions`: Alloy keeps its
read positions on a per-node `alloy_data` host volume, so a re-registration
does not re-ship old logs. A system job skips a node that lacks the volume
without an error, so the hostname list is pinned here.

Eval rows r1 to r3 of loop ticket `openobserve-logs`: both log sources also
send every line to OpenObserve, one stream per source, beside an unchanged
Loki writer.

Eval rows r1, r3 and r4 of loop ticket `nomad-log-job-label`: every Nomad
task line gains a `nomad_job` label after the file source. A sidecar lists the
node's allocations through the Nomad Task API with its workload identity and
writes them to a file Alloy reads. The file targets must not change, because
Alloy keys read positions by path plus target labels, and a changed key
replays the file from the top.
"""

import re
from pathlib import Path

import pytest

# cli/tests/<this file> -> repo root is two up.
REPO_ROOT = Path(__file__).resolve().parents[2]
DEPLOYMENTS = REPO_ROOT / "deployments"
INFRA = DEPLOYMENTS / "infrastructure"
JOBSPEC = INFRA / "services" / "alloy.hcl"
POLLER_PATH = "services/alloy/nomad_alloc_targets.py"
POLLER_SCRIPT = INFRA / POLLER_PATH

KV_NAME = "default/alloy/openobserve"
ALLOY_NODES = {"firebat", "jetson-orin-nano", "orangepi4a", "radxa-dragon-q6a", "ubuntu"}
OPENOBSERVE_ENDPOINT = "http://192.168.2.29:5080/api/default"

# The Tempo exporter as it stood before OpenObserve joined. Tempo keeps
# receiving every span until `tempo-removal`, so this block must not move.
TEMPO_EXPORTER = """
          client {
            endpoint = "192.168.2.47:4317"

            // Tempo's OTLP listener is plaintext gRPC on the LAN, the same
            // shape as the Loki push above.
            tls {
              insecure = true
            }
          }
        """

# The Loki writer as it stood before OpenObserve took logs. Loki keeps
# receiving every line until `grafana-loki-removal`, so this block must not move.
LOKI_WRITE = """
          endpoint {
            url = "http://192.168.2.47:3100/loki/api/v1/push"
          }
        """

# OpenObserve stream name -> the log source that feeds it.
LOG_STREAMS = {
    "nomad": r'^\s*loki\.source\.file "nomad_alloc"',
    "journal": r'^\s*loki\.source\.journal "journal"',
}


def _blocks(text: str, header: str) -> list[str]:
    """The bodies of every block whose opening line matches `header`, by brace depth."""
    bodies = []
    for match in re.finditer(header, text, re.M):
        start = text.index("{", match.start())
        depth = 0
        for i in range(start, len(text)):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            if depth == 0:
                bodies.append(text[start + 1 : i])
                break
        else:
            pytest.fail(f"block {header!r} never closes")
    return bodies


def _block(text: str, header: str) -> str:
    bodies = _blocks(text, header)
    if len(bodies) != 1:
        pytest.fail(f"expected one block matching {header!r}, found {len(bodies)}")
    return bodies[0]


def _attr(body: str, name: str) -> str | None:
    match = re.search(rf'^\s*{name}\s*=\s*"((?:[^"\\]|\\.)*)"', body, re.M)
    return match.group(1) if match else None


@pytest.fixture(scope="module")
def jobspec() -> str:
    return JOBSPEC.read_text()


@pytest.fixture(scope="module")
def templates(jobspec: str) -> dict[str, str]:
    """Each template block's body, keyed by its destination."""
    found = {}
    for body in _blocks(jobspec, r"^\s*template\s*\{"):
        destination = _attr(body, "destination")
        assert destination, "a template has no destination"
        found[destination] = body
    return found


@pytest.fixture(scope="module")
def config(templates: dict[str, str]) -> str:
    return templates["local/config.alloy"]


@pytest.fixture(scope="module")
def kv() -> str:
    return _block(
        (INFRA / "secrets.tf").read_text(), r'^resource "vault_kv_secret_v2" "alloy_openobserve"'
    )


@pytest.fixture(scope="module")
def job_call() -> str:
    return _block((INFRA / "services.tf").read_text(), r'^resource "nomad_job" "alloy"')


def _token_template(templates: dict[str, str]) -> tuple[str, str]:
    """The one template that reads a Vault secret, and its destination."""
    hits = [(dest, body) for dest, body in templates.items() if "with secret" in body]
    assert len(hits) == 1, f"expected one template reading Vault, found {[d for d, _ in hits]}"
    return hits[0]


# ---- r1: the placeholder, the KV path and the secrets/ file ----


def test_kv_placeholder_is_a_fixed_non_empty_non_token(kv: str) -> None:
    assert _attr(kv, "name") == KV_NAME
    data = re.search(r"data_json\s*=\s*jsonencode\(\{\s*token\s*=\s*\"([^\"]*)\"\s*\}\)", kv)
    assert data, 'data_json must be jsonencode({ token = "<literal>" })'
    placeholder = data.group(1)
    assert placeholder, "an empty password could make Alloy refuse its whole config"
    assert not placeholder.startswith("o2oi_"), "the placeholder looks like a real ingestion token"


def test_kv_placeholder_ignores_later_changes_to_its_data(kv: str) -> None:
    lifecycle = _block(kv, r"^\s*lifecycle\s*\{")
    assert re.search(r"ignore_changes\s*=\s*\[\s*data_json\s*\]", lifecycle)


def test_kv_placeholder_never_reads_the_real_token_into_state(kv: str) -> None:
    """ignore_changes alone still lets refresh copy the patched token into state."""
    assert re.search(r"^\s*disable_read\s*=\s*true\s*$", kv, re.M)


def test_kv_secret_path_is_passed_into_alloys_templatefile(job_call: str, jobspec: str) -> None:
    match = re.search(r"(\w+)\s*=\s*vault_kv_secret_v2\.alloy_openobserve\.path\b", job_call)
    assert match, "nomad_job.alloy does not pass the KV path into templatefile"
    assert f'with secret \\"${{{match.group(1)}}}\\"' in jobspec
    assigned = {
        name: value
        for name, value in re.findall(r"^\s*(\w+)\s*=\s*(.+?)\s*$", job_call, re.M)
        if name not in ("jobspec", "depends_on")
    }
    # The token never passes through Terraform. The only other value is the
    # nomad-allocs poller, read from disk (nomad-log-job-label).
    assert assigned == {
        match.group(1): "vault_kv_secret_v2.alloy_openobserve.path",
        "nomad_alloc_targets_script": f'file("${{path.module}}/{POLLER_PATH}")',
    }


def test_task_has_a_bare_vault_block_for_the_secret(jobspec: str) -> None:
    task = _block(jobspec, r'^\s*task "alloy"')
    assert re.search(r"^\s*vault\s*\{\s*\}", task, re.M)


def test_token_template_renders_into_secrets_not_local(templates: dict[str, str]) -> None:
    destination, body = _token_template(templates)
    assert destination.startswith("secrets/"), "local/ is readable through nomad alloc fs"
    assert ".Data.data.token" in body
    assert "with secret" not in templates["local/config.alloy"]


def test_token_template_restarts_alloy_when_the_secret_changes(templates: dict[str, str]) -> None:
    _, body = _token_template(templates)
    assert _attr(body, "change_mode") == "restart"


def test_token_template_renders_no_trailing_newline(templates: dict[str, str]) -> None:
    """A newline would become part of the Basic auth password."""
    _, body = _token_template(templates)
    data = _attr(body, "data")
    assert data is not None, "the token template's data must be a one-line string"
    assert re.fullmatch(
        r'\{\{ with secret \\"\$\{\w+\}\\" \}\}\{\{ \.Data\.data\.token \}\}\{\{ end \}\}', data
    ), f"the token template renders only the Vault value, not {data!r}"


def test_local_file_reads_the_secret_file_as_a_secret(
    templates: dict[str, str], config: str
) -> None:
    destination, _ = _token_template(templates)
    local_file = _block(config, r'^\s*local\.file "openobserve_token"')
    assert _attr(local_file, "filename") == f"/{destination}"
    assert re.search(r"^\s*is_secret\s*=\s*true\s*$", local_file, re.M)


# ---- r2: the second exporter ----


def test_tempo_exporter_is_unchanged(config: str) -> None:
    assert _block(config, r'^\s*otelcol\.exporter\.otlp "tempo"') == TEMPO_EXPORTER


def test_batch_processor_feeds_tempo_and_openobserve(config: str) -> None:
    batch = _block(config, r'^\s*otelcol\.processor\.batch "default"')
    traces = re.search(r"traces\s*=\s*\[([^\]]*)\]", batch)
    assert traces
    exporters = {item.strip() for item in traces.group(1).split(",") if item.strip()}
    assert exporters == {
        "otelcol.exporter.otlp.tempo.input",
        "otelcol.processor.transform.openobserve.input",
    }


def test_openobserve_exporter_posts_to_the_default_org(config: str) -> None:
    exporter = _block(config, r'^\s*otelcol\.exporter\.otlphttp "openobserve"')
    client = _block(exporter, r"^\s*client\s*\{")
    assert _attr(client, "endpoint") == OPENOBSERVE_ENDPOINT
    assert re.search(r"^\s*auth\s*=\s*otelcol\.auth\.basic\.openobserve\.handler\s*$", client, re.M)


def test_basic_auth_password_is_the_token_file(config: str) -> None:
    """OpenObserve ignores the username, so a fixed one is fine."""
    auth = _block(config, r'^\s*otelcol\.auth\.basic "openobserve"')
    assert _attr(auth, "username") == "alloy"
    assert re.search(r"^\s*password\s*=\s*local\.file\.openobserve_token\.content\s*$", auth, re.M)


def test_no_token_or_password_literal_in_deployments(jobspec: str) -> None:
    assert not re.search(r'password\s*=\s*"', jobspec)
    hits = [
        path.relative_to(REPO_ROOT)
        for path in DEPLOYMENTS.rglob("*")
        if path.suffix in (".tf", ".hcl") and "o2oi_" in path.read_text()
    ]
    assert hits == []


# ---- alloy-durable-positions r1: one alloy_data volume per node ----


@pytest.fixture(scope="module")
def alloy_volume() -> str:
    return _block(
        (INFRA / "services.tf").read_text(),
        r'^resource "nomad_dynamic_host_volume" "alloy_data"',
    )


def test_alloy_data_volume_is_named_and_uses_mkdir(alloy_volume: str) -> None:
    assert _attr(alloy_volume, "name") == "alloy_data"
    assert _attr(alloy_volume, "plugin_id") == "mkdir"


def test_alloy_data_volume_is_on_exactly_the_five_nodes(alloy_volume: str) -> None:
    for_each = re.search(r"^\s*for_each\s*=\s*toset\(\[([^\]]*)\]\)", alloy_volume, re.M)
    assert for_each, "alloy_data must be one resource with for_each = toset([...hostnames])"
    hostnames = re.findall(r'"([^"]+)"', for_each.group(1))
    assert len(hostnames) == len(set(hostnames))
    assert set(hostnames) == ALLOY_NODES
    constraint = _block(alloy_volume, r"^\s*constraint\s*\{")
    assert _attr(constraint, "attribute") == "$${attr.unique.hostname}"
    assert re.search(r"^\s*value\s*=\s*each\.(key|value)\s*$", constraint, re.M)


def test_alloy_data_volume_offers_single_node_writer(alloy_volume: str) -> None:
    """A volume offering only single-node-single-writer matches no claim."""
    capabilities = _blocks(alloy_volume, r"^\s*capability\s*\{")
    assert capabilities
    for capability in capabilities:
        assert _attr(capability, "access_mode") == "single-node-writer"
        assert _attr(capability, "attachment_mode") == "file-system"


def test_alloy_job_depends_on_the_alloy_data_volumes(job_call: str) -> None:
    assert re.search(
        r"^\s*depends_on\s*=\s*\[\s*nomad_dynamic_host_volume\.alloy_data\s*\]", job_call, re.M
    )


# ---- alloy-durable-positions r2: positions on that volume ----


def test_storage_group_claims_the_host_volume(jobspec: str) -> None:
    group = _block(jobspec, r'^\s*group "alloy"')
    claim = _block(group, r'^\s*volume "alloy_data"')
    assert _attr(claim, "type") == "host"
    assert _attr(claim, "source") == "alloy_data"
    assert _attr(claim, "access_mode") == "single-node-writer"
    assert _attr(claim, "attachment_mode") == "file-system"


def test_storage_path_is_under_the_volume_mount_not_the_alloc_dir(jobspec: str) -> None:
    task = _block(jobspec, r'^\s*task "alloy"')
    mount = _block(task, r"^\s*volume_mount\s*\{")
    assert _attr(mount, "volume") == "alloy_data"
    destination = (_attr(mount, "destination") or "").rstrip("/")
    assert destination.startswith("/")
    paths = re.findall(r'"--storage\.path=([^"]*)"', task)
    assert len(paths) == 1, f"expected one --storage.path flag, found {paths}"
    path = paths[0].rstrip("/")
    assert path == destination or path.startswith(destination + "/")
    assert not path.startswith("/alloc")


def test_storage_keeps_the_log_source_labels(config: str) -> None:
    """Positions are keyed by component, so renaming a source re-ships its logs."""
    assert re.findall(r'^\s*loki\.source\.file "([^"]+)"', config, re.M) == ["nomad_alloc"]
    assert re.findall(r'^\s*loki\.source\.journal "([^"]+)"', config, re.M) == ["journal"]


# ---- openobserve-logs r1: each source keeps Loki and gains a stream ----


def _forward_to(body: str) -> set[str]:
    match = re.search(r"^\s*forward_to\s*=\s*\[([^\]]*)\]", body, re.M)
    assert match, "the source has no forward_to list"
    return {item.strip() for item in match.group(1).split(",") if item.strip()}


def test_openobserve_journal_source_forwards_to_loki_write_and_own_stream(config: str) -> None:
    """LOG_STREAMS finds the source by its label, so a renamed source fails here too."""
    assert _forward_to(_block(config, LOG_STREAMS["journal"])) == {
        "loki.write.default.receiver",
        "otelcol.receiver.loki.journal.receiver",
    }


def test_openobserve_loki_write_is_unchanged(config: str) -> None:
    assert _block(config, r'^\s*loki\.write "default"') == LOKI_WRITE


# ---- openobserve-logs r2: receiver, batch, exporter per stream ----


def _list_attr(body: str, name: str) -> list[str]:
    match = re.search(rf"^\s*{name}\s*=\s*\[([^\]]*)\]", body, re.M)
    assert match, f"no {name} list"
    return [item.strip() for item in match.group(1).split(",") if item.strip()]


@pytest.mark.parametrize("stream", sorted(LOG_STREAMS))
def test_openobserve_log_stream_batches_between_receiver_and_exporter(
    config: str, stream: str
) -> None:
    receiver = _block(config, rf'^\s*otelcol\.receiver\.loki "{stream}"')
    output = _block(receiver, r"^\s*output\s*\{")
    assert _list_attr(output, "logs") == [f"otelcol.processor.batch.{stream}.input"]

    batch = _block(config, rf'^\s*otelcol\.processor\.batch "{stream}"')
    assert _attr(batch, "timeout") == "5s"
    assert re.search(r"^\s*send_batch_max_size\s*=\s*2000\s*$", batch, re.M)
    output = _block(batch, r"^\s*output\s*\{")
    assert _list_attr(output, "logs") == [f"otelcol.exporter.otlphttp.{stream}.input"]


@pytest.mark.parametrize("stream", sorted(LOG_STREAMS))
def test_openobserve_log_exporter_names_its_stream_and_rides_out_an_outage(
    config: str, stream: str
) -> None:
    exporter = _block(config, rf'^\s*otelcol\.exporter\.otlphttp "{stream}"')
    client = _block(exporter, r"^\s*client\s*\{")
    assert _attr(client, "endpoint") == OPENOBSERVE_ENDPOINT
    headers = re.search(r"^\s*headers\s*=\s*\{([^}]*)\}", client, re.M)
    assert headers, "the exporter sets no headers"
    assert dict(re.findall(r'"([^"]+)"\s*=\s*"([^"]*)"', headers.group(1))) == {
        "stream-name": stream
    }
    retry = _block(exporter, r"^\s*retry_on_failure\s*\{")
    assert _attr(retry, "max_elapsed_time") == "15m"
    queue = _block(exporter, r"^\s*sending_queue\s*\{")
    assert re.search(r"^\s*queue_size\s*=\s*1000\s*$", queue, re.M)


def test_openobserve_log_exporters_are_one_per_stream(config: str) -> None:
    names = re.findall(r'^\s*otelcol\.exporter\.otlphttp "([^"]+)"', config, re.M)
    assert sorted(names) == sorted(["openobserve", *LOG_STREAMS])


# ---- openobserve-logs r3: the trace token, journald age, no tail_from_end ----


@pytest.mark.parametrize("stream", sorted(LOG_STREAMS))
def test_openobserve_log_exporter_uses_the_token_file(config: str, stream: str) -> None:
    exporter = _block(config, rf'^\s*otelcol\.exporter\.otlphttp "{stream}"')
    client = _block(exporter, r"^\s*client\s*\{")
    assert re.search(r"^\s*auth\s*=\s*otelcol\.auth\.basic\.openobserve\.handler\s*$", client, re.M)
    auth = _block(config, r'^\s*otelcol\.auth\.basic "openobserve"')
    assert re.search(r"^\s*password\s*=\s*local\.file\.openobserve_token\.content\s*$", auth, re.M)


def test_openobserve_no_token_literal_in_alloy(jobspec: str) -> None:
    assert "o2oi_" not in jobspec
    assert not re.search(r'password\s*=\s*"', jobspec)
    assert not re.search(r'"[Aa]uthorization"\s*=', jobspec)


def test_openobserve_journal_age_is_one_hour(config: str) -> None:
    """With no cursor, or an old one, the source seeks to now minus max_age."""
    assert _attr(_block(config, LOG_STREAMS["journal"]), "max_age") == "1h"


def test_openobserve_file_source_sets_no_tail_from_end(config: str) -> None:
    """tail_from_end drops the first lines of every new or rotated alloc file."""
    assert "tail_from_end" not in config


# ---- llm-spans-identity r1: one LLM span per Bifrost call in OpenObserve ----

# spike:llm-spans-identity/6's statements, verbatim as Alloy reads them. The
# first copies a Claude Code root's session.id so Sessions still groups it,
# unless the call already has a conversation id or the wrapper's traceloop
# session. The second strips the keys OpenObserve's is_llm_trace matches from
# Bifrost's root, except on a policy refusal, whose root is its only LLM span.
LLM_SPAN_STATEMENTS = [
    'set(attributes["gen_ai.conversation.id"], attributes["session.id"])'
    ' where resource.attributes["service.name"] == "bifrost"'
    " and kind == SPAN_KIND_SERVER"
    ' and attributes["session.id"] != nil'
    ' and attributes["gen_ai.conversation.id"] == nil'
    ' and attributes["traceloop.association.properties.session_id"] == nil',
    "delete_matching_keys(attributes,"
    ' "^(gen_ai\\\\.(operation|provider|request|response|usage|input|output|system|agent'
    '|prompt|completion|tool)|llm\\\\.|input|output)")'
    ' where resource.attributes["service.name"] == "bifrost"'
    " and kind == SPAN_KIND_SERVER"
    ' and not IsMatch(attributes["bifrost.error.type"], "^policy_")',
]


@pytest.fixture(scope="module")
def llm_span_transform(config: str) -> str:
    return _block(config, r'^\s*otelcol\.processor\.transform "openobserve"')


def test_llm_span_transform_ignores_errors_in_span_context(llm_span_transform: str) -> None:
    assert _attr(llm_span_transform, "error_mode") == "ignore"
    statements = _block(llm_span_transform, r"^\s*trace_statements\s*\{")
    assert _attr(statements, "context") == "span"


def test_llm_span_transform_holds_the_spike_statements_in_order(
    llm_span_transform: str,
) -> None:
    """They come first. test_openobserve_db_metrics.py tests the database rename after them."""
    statements = _block(llm_span_transform, r"^\s*trace_statements\s*\{")
    found = re.findall(r"`([^`]*)`", statements)
    assert found[: len(LLM_SPAN_STATEMENTS)] == LLM_SPAN_STATEMENTS


def test_llm_span_transform_feeds_only_the_openobserve_exporter(llm_span_transform: str) -> None:
    output = _block(llm_span_transform, r"^\s*output\s*\{")
    assert _list_attr(output, "traces") == ["otelcol.exporter.otlphttp.openobserve.input"]


def test_llm_span_transform_is_the_only_way_into_openobserve_and_not_into_tempo(
    config: str,
) -> None:
    feeds_openobserve = re.findall(r"otelcol\.exporter\.otlphttp\.openobserve\.input", config)
    assert len(feeds_openobserve) == 1, "only the transform may feed the trace exporter"
    batch = _block(config, r'^\s*otelcol\.processor\.batch "default"')
    output = _block(batch, r"^\s*output\s*\{")
    assert "otelcol.exporter.otlp.tempo.input" in _list_attr(output, "traces")
    assert "otelcol.processor.transform.openobserve.input" in _list_attr(output, "traces")


# ---- openobserve-log-trace-links r2: trace_id becomes a nomad column ----


@pytest.fixture(scope="module")
def trace_id_process(config: str) -> str:
    return _block(config, r'^\s*loki\.process "nomad_trace_id"')


def test_trace_id_nomad_source_forwards_to_loki_write_and_the_process(config: str) -> None:
    """Loki stays unparsed: only the OpenObserve leg goes through the process.

    Since `nomad-log-job-label` both legs leave the source through loki.enrich.
    """
    assert _forward_to(_block(config, r'^\s*loki\.enrich "nomad_job"')) == {
        "loki.write.default.receiver",
        "loki.process.nomad_trace_id.receiver",
    }


def test_trace_id_process_extracts_and_labels_trace_id(trace_id_process: str) -> None:
    stage_json = _block(trace_id_process, r"^\s*stage\.json\s*\{")
    assert re.search(r'expressions\s*=\s*\{\s*trace_id\s*=\s*""\s*\}', stage_json)
    stage_labels = _block(trace_id_process, r"^\s*stage\.labels\s*\{")
    assert re.search(r'values\s*=\s*\{\s*trace_id\s*=\s*""\s*\}', stage_labels)
    assert trace_id_process.index("stage.json") < trace_id_process.index("stage.labels")


def test_trace_id_process_feeds_only_the_nomad_stream(trace_id_process: str) -> None:
    assert _forward_to(trace_id_process) == {"otelcol.receiver.loki.nomad.receiver"}


def test_trace_id_reaches_the_nomad_receiver_only_through_the_process(config: str) -> None:
    feeders = [
        m.group(0)
        for m in re.finditer(r"forward_to\s*=\s*\[[^\]]*\]", config)
        if "otelcol.receiver.loki.nomad.receiver" in m.group(0)
    ]
    assert len(feeders) == 1
    assert feeders[0] in _block(config, r'^\s*loki\.process "nomad_trace_id"')


def test_trace_id_process_is_the_only_one_and_the_journal_gets_none(config: str) -> None:
    assert re.findall(r'^\s*loki\.process "([^"]+)"', config, re.M) == ["nomad_trace_id"]
    assert "loki.process" not in _block(config, LOG_STREAMS["journal"])


def test_trace_id_loki_write_is_unchanged(config: str) -> None:
    assert _block(config, r'^\s*loki\.write "default"') == LOKI_WRITE


def test_trace_id_nomad_source_keeps_its_label(config: str) -> None:
    assert re.findall(r'^\s*loki\.source\.file "([^"]+)"', config, re.M) == ["nomad_alloc"]


# ---- nomad-log-job-label r4: nomad_job added after the file source ----

# The nomad_alloc file targets and relabel rules as they stood before
# nomad_job. A change to either rekeys every read position and replays every
# alloc log from the top (spike:nomad-log-job-label/1).
NOMAD_FILE_MATCH = """
          path_targets = [{
            __path__ = "/nomad/alloc/*/alloc/logs/*.std*.[0-9]*",
            job      = "nomad",
            host     = "{{ env "node.unique.name" }}",
          }]
        """

NOMAD_RELABEL_RULES = [
    (
        "/nomad/alloc/([^/]+)/alloc/logs/[^.]+\\\\.std(?:out|err)\\\\.[0-9]+",
        "alloc_id",
    ),
    (
        "/nomad/alloc/[^/]+/alloc/logs/([^.]+)\\\\.std(?:out|err)\\\\.[0-9]+",
        "task",
    ),
    (
        "/nomad/alloc/[^/]+/alloc/logs/[^.]+\\\\.(std(?:out|err))\\\\.[0-9]+",
        "stream",
    ),
]

PYTHON_IMAGE = (
    "docker.io/library/python"
    "@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
)
TARGETS_FILE = "/alloc/nomad_allocs.json"


@pytest.fixture(scope="module")
def enrich(config: str) -> str:
    return _block(config, r'^\s*loki\.enrich "nomad_job"')


@pytest.fixture(scope="module")
def poller_task(jobspec: str) -> str:
    return _block(jobspec, r'^\s*task "nomad-allocs"')


def _memory(task: str) -> int:
    resources = _block(task, r"^\s*resources\s*\{")
    match = re.search(r"^\s*memory\s*=\s*(\d+)\s*$", resources, re.M)
    assert match, "the task reserves no memory"
    assert "memory_max" not in resources, "oversubscription is off, so memory_max is ignored"
    return int(match.group(1))


def _cpu(task: str) -> int:
    match = re.search(r"^\s*cpu\s*=\s*(\d+)\s*$", _block(task, r"^\s*resources\s*\{"), re.M)
    assert match, "the task reserves no CPU"
    return int(match.group(1))


def test_nomad_job_file_targets_are_unchanged(config: str) -> None:
    assert _block(config, r'^\s*local\.file_match "nomad_alloc"') == NOMAD_FILE_MATCH


def test_nomad_job_file_relabel_rules_are_unchanged(config: str) -> None:
    relabel = _block(config, r'^\s*discovery\.relabel "nomad_alloc"')
    assert re.search(
        r"^\s*targets\s*=\s*local\.file_match\.nomad_alloc\.targets\s*$", relabel, re.M
    )
    rules = [
        (_attr(rule, "regex"), _attr(rule, "target_label"))
        for rule in _blocks(relabel, r"^\s*rule\s*\{")
    ]
    assert rules == NOMAD_RELABEL_RULES


def test_nomad_job_file_source_reads_the_unchanged_targets(config: str) -> None:
    source = _block(config, LOG_STREAMS["nomad"])
    assert re.search(r"^\s*targets\s*=\s*discovery\.relabel\.nomad_alloc\.output\s*$", source, re.M)


def test_nomad_job_file_source_forwards_only_to_enrich(config: str) -> None:
    assert _forward_to(_block(config, LOG_STREAMS["nomad"])) == {"loki.enrich.nomad_job.receiver"}


def test_nomad_job_enrich_matches_alloc_id_and_copies_only_nomad_job(enrich: str) -> None:
    assert re.search(r"^\s*targets\s*=\s*discovery\.file\.nomad_allocs\.targets\s*$", enrich, re.M)
    assert _attr(enrich, "target_match_label") == "alloc_id"
    assert _attr(enrich, "logs_match_label") in (None, "alloc_id")
    assert _list_attr(enrich, "labels_to_copy") == ['"nomad_job"']


def test_nomad_job_enrich_feeds_loki_and_the_openobserve_leg(enrich: str) -> None:
    assert _forward_to(enrich) == {
        "loki.write.default.receiver",
        "loki.process.nomad_trace_id.receiver",
    }


def test_nomad_job_discovery_file_reads_the_pollers_file(config: str) -> None:
    discovery = _block(config, r'^\s*discovery\.file "nomad_allocs"')
    assert _list_attr(discovery, "files") == [f'"{TARGETS_FILE}"']
    assert _attr(discovery, "refresh_interval") == "15s"


def test_nomad_job_alloy_runs_at_experimental_stability(jobspec: str) -> None:
    """loki.enrich is experimental in v1.19.2 and refuses to load without it."""
    task = _block(jobspec, r'^\s*task "alloy"')
    assert '"--stability.level=experimental"' in task


# ---- nomad-log-job-label r3: the nomad-allocs poller task ----


def test_nomad_allocs_task_is_a_poststart_sidecar_on_podman(poller_task: str) -> None:
    """Alloy must not wait for the poller (spike:nomad-log-job-label/16)."""
    assert _attr(poller_task, "driver") == "podman"
    lifecycle = _block(poller_task, r"^\s*lifecycle\s*\{")
    assert _attr(lifecycle, "hook") == "poststart"
    assert re.search(r"^\s*sidecar\s*=\s*true\s*$", lifecycle, re.M)


def test_nomad_allocs_task_crashes_never_fail_the_alloc(poller_task: str) -> None:
    """Under the default mode = "fail", repeated crashes would stop Alloy too."""
    assert _attr(_block(poller_task, r"^\s*restart\s*\{"), "mode") == "delay"


def test_nomad_allocs_task_runs_the_script_on_pinned_python(poller_task: str) -> None:
    config = _block(poller_task, r"^\s*config\s*\{")
    assert _attr(config, "image") == PYTHON_IMAGE
    assert re.search(r'"/local/nomad_alloc_targets\.py"', config)


def test_nomad_allocs_task_has_its_workload_identity_and_node_id(poller_task: str) -> None:
    identity = _block(poller_task, r"^\s*identity\s*\{")
    assert re.search(r"^\s*env\s*=\s*true\s*$", identity, re.M)
    env = _block(poller_task, r"^\s*env\s*\{")
    # $$ because alloy.hcl is a templatefile: Nomad, not Terraform, fills it.
    assert _attr(env, "NODE_ID") == "$${node.unique.id}"
    assert _attr(env, "TARGETS_FILE") == TARGETS_FILE


def test_nomad_allocs_task_renders_the_script_passed_from_services_tf(
    poller_task: str, job_call: str
) -> None:
    template = _block(poller_task, r"^\s*template\s*\{")
    assert _attr(template, "left_delimiter") == "<<<<"
    assert _attr(template, "right_delimiter") == ">>>>"
    assert _attr(template, "destination") == "local/nomad_alloc_targets.py"
    heredoc = re.search(r"^\s*data\s*=\s*<<(\w+)\n(.*?)^\1$", template, re.M | re.S)
    assert heredoc, "data must be a plain << heredoc, which strips no indent"
    var = re.fullmatch(r"\$\{(\w+)\}\n", heredoc.group(2))
    assert var, "the script variable must sit alone at column 0, or Python reads an indent"
    assert re.search(
        rf'^\s*{var.group(1)}\s*=\s*file\("\$\{{path\.module\}}/services/alloy/nomad_alloc_targets\.py"\)',
        job_call,
        re.M,
    )
    assert POLLER_SCRIPT.is_file()


def test_nomad_allocs_task_rendered_script_is_the_file_byte_for_byte(poller_task: str) -> None:
    """What templatefile then the heredoc hand consul-template, which leaves it be."""
    template = _block(poller_task, r"^\s*template\s*\{")
    heredoc = re.search(r"^\s*data\s*=\s*<<(\w+)\n(.*?)^\1$", template, re.M | re.S)
    assert heredoc
    script = POLLER_SCRIPT.read_text()
    rendered = heredoc.group(2).replace("${nomad_alloc_targets_script}", script)
    # The heredoc keeps the newline before its end marker: one extra blank line.
    assert rendered == script + "\n"


def test_nomad_allocs_task_resources_come_out_of_alloys(jobspec: str, poller_task: str) -> None:
    """orangepi4a and ubuntu have no memory left: the job's totals must not grow."""
    alloy = _block(jobspec, r'^\s*task "alloy"')
    assert (_memory(alloy), _memory(poller_task)) == (108, 20)
    assert (_cpu(alloy), _cpu(poller_task)) == (180, 20)


def test_nomad_allocs_task_alloy_oom_kills_never_fail_the_alloc(jobspec: str) -> None:
    """Alloy now runs under 108 MB; mode = "fail" would stop a node's logs."""
    alloy = _block(jobspec, r'^\s*task "alloy"')
    assert _attr(_block(alloy, r"^\s*restart\s*\{"), "mode") == "delay"


def test_nomad_allocs_task_alloys_go_runtime_is_held_under_its_limit(jobspec: str) -> None:
    """Measured next-GC targets reach 85 MiB (spike:nomad-log-job-label/14)."""
    env = _block(_block(jobspec, r'^\s*task "alloy"'), r"^\s*env\s*\{")
    assert _attr(env, "GOMEMLIMIT") == "92MiB"


# ---- nomad-log-job-label r1: the poller's Nomad ACL policy ----


@pytest.fixture(scope="module")
def allocs_policy() -> str:
    return _block(
        (INFRA / "machine_roles.tf").read_text(),
        r'^resource "nomad_acl_policy" "alloy_nomad_allocs"',
    )


def test_alloy_nomad_allocs_policy_is_written_with_the_management_provider(
    allocs_policy: str,
) -> None:
    assert re.search(r"^\s*provider\s*=\s*nomad\.manage\s*$", allocs_policy, re.M)


def test_alloy_nomad_allocs_policy_attaches_to_the_poller_task_only(allocs_policy: str) -> None:
    job_acl = _block(allocs_policy, r"^\s*job_acl\s*\{")
    assert {name: _attr(job_acl, name) for name in ("namespace", "job_id", "group", "task")} == {
        "namespace": "default",
        "job_id": "alloy",
        "group": "alloy",
        "task": "nomad-allocs",
    }


def test_alloy_nomad_allocs_policy_grants_only_read_job(allocs_policy: str) -> None:
    rules = re.search(r"rules_hcl\s*=\s*<<-?EOT\n(.*?)\n\s*EOT", allocs_policy, re.S)
    assert rules, "rules_hcl must be a heredoc"
    body = re.sub(r"#[^\n]*", "", rules.group(1))
    assert re.sub(r"\s+", " ", body).strip() == (
        'namespace "default" { capabilities = ["read-job"] }'
    )
