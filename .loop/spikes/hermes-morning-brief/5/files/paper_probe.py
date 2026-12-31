"""Do the newspaper jobs still send their PDF from the sandbox? Reads the live job records and logs.
Prints counts and states only. Exit 0 means that both jobs have a terminal and that the newest
delivery of each came with a newspaper PDF fetched from the sandbox and no attachment error.
"""
import datetime, glob, logging, os, re, sys

os.environ["HERMES_HOME"] = "/opt/data"
logging.disable(logging.CRITICAL)
from cron.jobs import load_jobs
from cron.scheduler import _resolve_cron_disabled_toolsets, _resolve_cron_enabled_toolsets
from hermes_cli.config import load_config
from tools.toolsets import _select_tool_names

WINDOW = 120
TROUBLE = re.compile("media send failed|failed to send media|attachment dropped|not delivered|dropped by media|Skipping .*not found on this host")
config, bad = load_config(), []
stamp = lambda line: datetime.datetime.strptime(line[:19], "%Y-%m-%d %H:%M:%S")
lines = set()
for name in glob.glob("/opt/data/logs/*.log*"):
    with open(name, errors="replace") as file:
        lines.update(l for l in file if re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", l))
fetched = sorted(stamp(l) for l in lines if "Fetched remote media" in l and "/newspaper/" in l and ".pdf" in l)
trouble = sorted(stamp(l) for l in lines if TROUBLE.search(l))
print("newspaper PDFs fetched from the sandbox, in the logs kept:", len(fetched))
near = lambda moment, events: any(abs((moment - e).total_seconds()) <= WINDOW for e in events)
for name in ("daily-brief-daily", "weekly-brief-sunday"):
    found = [j for j in load_jobs() if j.get("name") == name]
    if len(found) != 1:
        bad.append(name)
        print(name, "records:", len(found))
        continue
    job = found[0]
    tools = _select_tool_names(_resolve_cron_enabled_toolsets(job, config), _resolve_cron_disabled_toolsets(config), quiet_mode=True)
    sent = sorted(stamp(l) for l in lines if "delivered to telegram" in l and (f"Job '{job['id']}'" in l or f"Job '{name}'" in l))
    kinds = "".join("P" if near(s, fetched) else "-" for s in sent)
    print(f"{name}: enabled {bool(job.get('enabled'))} | terminal {'terminal' in tools} | last delivery error {bool(job.get('last_delivery_error'))}"
          f" | delivered {len(sent)}, with PDF {kinds.count('P')}, oldest to newest {kinds} | attachment trouble near a delivery {sum(near(s, trouble) for s in sent)}"
          f" | days since the newest {(datetime.datetime.now() - sent[-1]).days if sent else None}")
    if not (job.get("enabled") and "terminal" in tools and not job.get("last_delivery_error") and kinds.endswith("P") and not near(sent[-1], trouble)):
        bad.append(name)
print("not as wanted:", bad or "nothing")
sys.exit(bool(bad))
