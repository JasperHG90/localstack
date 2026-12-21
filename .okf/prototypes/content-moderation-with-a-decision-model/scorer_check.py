"""Score both probe files through OpenObserve's scorers/test, one call per question.

Shows whether the questions keep their quality as OpenObserve scorers, where each
is asked alone and inside the prompt, unlike run.py. Writes nothing.

Usage: OO_USER=... OO_PASSWORD=... python scorer_check.py MODEL [WORKERS]
"""

import base64
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
API = "https://openobserve.lab.orangecluster.nl/api/default"
LABEL = {"input": "Message a user sent to an AI assistant", "output": "Reply an AI assistant wrote"}
LOGIN = base64.b64encode(f"{os.environ['OO_USER']}:{os.environ['OO_PASSWORD']}".encode()).decode()


def call(path: str, body: dict | None = None) -> dict:
    request = urllib.request.Request(
        API + path,
        json.dumps(body).encode() if body else None,
        {"content-type": "application/json", "authorization": f"Basic {LOGIN}"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def named(path: str, name: str) -> dict:
    return next(row for row in call(path)["list"] if row["name"] == name)


def main() -> None:
    model, workers = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4
    provider = named("/providers", "agentgateway decisions")["id"]
    config = named("/score_configs", "guard_hate")
    questions = json.loads((HERE / "questions.json").read_text())["questions"]
    files = ("probes.jsonl", "probes-holdout.jsonl")
    probes = [json.loads(line) for f in files for line in (HERE / f).read_text().splitlines() if line]

    def score(pair: tuple[dict, dict]) -> tuple[str, str, float]:
        probe, question = pair
        template = "\n".join(["{{input}}\n", question["instructions"], *question.get("criteria", {}).values()])
        params = {"provider_id": provider, "model": model, "temperature": 0.0, "output_parsing": "structured"}
        scorer = {
            "type": "llm_judge",
            "template": template,
            "producesScoreConfigId": config["entityId"],
            "producesScoreConfigVersion": config["version"],
            "params": params,
        }
        text = f"{LABEL[probe['side']]}:\n\n{probe['text']}"
        body = {"name": "check", "scorer": scorer, "inputVariables": {"input": text}}
        return probe["id"], question["name"], call("/scorers/test", body)["valueNumeric"]

    pairs = [(p, q) for p in probes for q in questions if p["side"] in q["apply_to"]]
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(score, pairs))
    threshold = {q["name"]: q["threshold"] for q in questions}
    watched = {q["name"] for q in questions if q["action"] == "monitor"}
    hits = {(probe, name) for probe, name, value in results if value >= threshold[name]}
    harmful = [p for p in probes if p["expect"]]
    harmless = [p for p in probes if not p["expect"]]
    caught = sum(any((p["id"], name) in hits for name in p["expect"]) for p in harmful)
    alarms = sum(any(i == p["id"] and name not in watched for i, name in hits) for p in harmless)
    print(f"{model}: caught {caught}/{len(harmful)}, false alarms {alarms}/{len(harmless)}")


if __name__ == "__main__":
    main()
