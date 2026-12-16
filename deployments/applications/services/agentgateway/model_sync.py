#!/usr/bin/env python3
"""Write agentgateway's config from each provider's model list, once a day.

agentgateway cannot ask a provider which models it has, and a model served by
two keys needs an entry per key. So this reads providers.yaml (as JSON), calls
GET <base_url>/models on each, and adds the entries to the base config.
agentgateway watches both files it writes and reloads them without a restart.

A provider that does not answer keeps the models it had, and that provider
alone is asked again after RETRY_SECONDS. With ONCE set it writes the files and
ends, so a first run can finish before the gateway starts, and it fails when a
required provider has no models. The config names keys as $VARIABLES, so no key
is written. Nomad reads this file inside a jobspec, so it must not hold a dollar
sign or percent sign followed by a brace.

Stdlib only, so it runs on a stock python image with no build.
"""

from __future__ import annotations

import http.client
import json
import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

DAY_SECONDS = 86400
RETRY_SECONDS = 900
# Asked once per model, and Nomad gives a deployment 5 minutes to get healthy.
DETAILS_TIMEOUT = 5
UNREADABLE = (
    OSError,
    http.client.HTTPException,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
)
EVICT = {
    "unhealthyExpression": "response.code in [401, 403, 429] || response.code >= 500",
    "eviction": {"duration": "30s", "consecutiveFailures": 1, "restoreHealth": 1.0},
}

Json = dict[str, Any]


def fetch(
    url: str, key: str | None = None, body: Json | None = None, timeout: int = 20
) -> Json:
    headers = {"content-type": "application/json", "user-agent": "model-sync"}
    if key:
        headers["authorization"] = f"Bearer {key}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data, headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        result: Json = json.load(response)
    return result


def listed_info(entry: Json) -> Json:
    """Model data from the list itself, for the providers that put it there."""
    info: Json = {}
    for field in ("context_length", "context_window", "max_model_len"):
        if isinstance(entry.get(field), int):
            info["limits"] = {"context": entry[field]}
            break
    shape = entry.get("architecture") or {}
    if shape.get("input_modalities"):
        info["modalities"] = {
            "input": shape["input_modalities"],
            "output": shape.get("output_modalities") or ["text"],
        }
    return info


def ollama_info(base_url: str, model: str) -> Json:
    shown = fetch(
        base_url.removesuffix("/v1") + "/api/show",
        body={"model": model},
        timeout=DETAILS_TIMEOUT,
    )
    can = shown.get("capabilities") or []
    info: Json = {
        "modalities": {
            "input": ["text", "image"] if "vision" in can else ["text"],
            "output": ["text"],
        },
        "capabilities": {"toolCall": "tools" in can, "reasoning": "thinking" in can},
    }
    for field, value in (shown.get("model_info") or {}).items():
        if field.endswith(".context_length"):
            info["limits"] = {"context": value}
    return info


def read_models(provider: Json, known: dict[str, Json]) -> dict[str, Json]:
    """Each model the provider lists, with what is known about it."""
    key = os.environ.get(provider["keys"][0])
    models = {}
    for entry in fetch(provider["base_url"] + "/models", key)["data"]:
        info = listed_info(entry)
        if provider.get("details") == "ollama":
            try:
                info |= ollama_info(provider["base_url"], entry["id"])
            except UNREADABLE as error:
                info = known.get(entry["id"], info)
                print(f"{entry['id']}: no details, {error}", file=sys.stderr)
        models[entry["id"]] = info
    if not models:
        raise ValueError("the model list is empty")
    return models


def entries(
    name: str, provider: Json, models: dict[str, Json]
) -> tuple[list[Json], list[Json]]:
    """One entry per model and key, plus a virtual model over the keys when there are several."""
    keys = provider["keys"]
    real, virtual = [], []
    for model in sorted(models):
        pool = (
            [f"{name}/{model}"]
            if len(keys) == 1
            else [f"{name}-{n}/{model}" for n in range(1, len(keys) + 1)]
        )
        for entry_name, key in zip(pool, keys, strict=True):
            entry: Json = {
                "name": entry_name,
                "provider": {
                    "custom": {
                        "providerOverride": name,
                        "formats": [{"type": kind} for kind in provider["formats"]],
                    }
                },
                # /v1/models finds a model's data by params.model only.
                "params": {
                    "baseUrl": provider["base_url"],
                    "apiKey": "$" + key,
                    "model": model,
                },
                # A metric label reads this, to tell which key still serves.
                "responseHeaders": {"set": {"x-upstream-key": key.lower()}},
            }
            if len(keys) > 1:
                entry |= {"visibility": "internal", "health": EVICT}
            real.append(entry)
        if len(keys) > 1:
            targets = [{"model": target, "priority": 0} for target in pool]
            virtual.append(
                {
                    "name": f"{name}/{model}",
                    "routing": {"failover": {"targets": targets}},
                }
            )
    return real, virtual


def build(
    base: Json, providers: Json, found: dict[str, dict[str, Json]]
) -> tuple[Json, Json]:
    """The gateway config and the model data file."""
    llm = base["llm"]
    real, virtual = list(llm.get("models") or []), list(llm.get("virtualModels") or [])
    for name, models in found.items():
        more_real, more_virtual = entries(name, providers[name], models)
        real += more_real
        virtual += more_virtual
    config = base | {"llm": llm | {"models": real, "virtualModels": virtual}}
    return config, {
        "providers": {name: {"models": models} for name, models in found.items()}
    }


def write(path: Path, content: Json) -> None:
    """Replace the file whole, so the gateway never reads half of one, and only
    when it changed, because the gateway reloads on every write."""
    text = json.dumps(content, indent=1, sort_keys=True)
    if path.exists() and path.read_text() == text:
        return
    partial = path.with_name(path.name + ".partial")
    partial.write_text(text)
    partial.replace(path)


def sync(
    base: Json,
    providers: Json,
    found: dict[str, dict[str, Json]],
    out: Path,
    ask: list[str],
) -> list[str]:
    """Refresh `found` for the providers in `ask` and write both files. Returns
    the ones that did not answer."""
    away = []
    for name in ask:
        try:
            found[name] = read_models(providers[name], found.get(name, {}))
            print(f"{name}: {len(found[name])} models", flush=True)
        except UNREADABLE as error:
            away.append(name)
            print(
                f"{name}: keeping {len(found.get(name, {}))} models, {error}",
                file=sys.stderr,
                flush=True,
            )
    config, catalog = build(base, providers, found)
    write(out / "models.json", catalog)
    write(out / "gateway.json", config)
    return away


def last_found(out: Path, providers: Json) -> dict[str, dict[str, Json]]:
    """The models an earlier run wrote, for a provider that is away right now."""
    try:
        written = json.loads((out / "models.json").read_text())["providers"]
    except (OSError, ValueError, KeyError):
        return {}
    return {name: written[name]["models"] for name in providers if name in written}


def main() -> None:
    base = json.loads(Path(os.environ["BASE_CONFIG"]).read_text())
    providers = json.loads(Path(os.environ["PROVIDERS"]).read_text())
    out = Path(os.environ["OUT_DIR"])
    found = last_found(out, providers)
    while True:
        tomorrow = time.monotonic() + DAY_SECONDS
        away = sync(base, providers, found, out, list(providers))
        if os.environ.get("ONCE"):
            missing = [
                n for n, p in providers.items() if p.get("required") and n not in found
            ]
            sys.exit(f"no models from {', '.join(missing)}" if missing else 0)
        while away and time.monotonic() + RETRY_SECONDS < tomorrow:
            time.sleep(RETRY_SECONDS)
            away = sync(base, providers, found, out, away)
        time.sleep(max(0, tomorrow - time.monotonic()))


if __name__ == "__main__":
    main()
