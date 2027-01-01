"""The newest run of the job morning-brief on the Mac. Prints counts and states only."""
import collections, glob, json, os, re, sqlite3
H = "/opt/data"
PARTS = ("Today", "Mail that needs you", "Waiting for your reply", "From your voice memos")
ro = lambda p: sqlite3.connect(f"file:{p}?mode=ro", uri=True)
d = json.load(open(f"{H}/cron/jobs.json"))
[job] = [j for j in d.get("jobs", d) if j["name"] == "morning-brief"]
print("job: toolsets", job["enabled_toolsets"], "| deliver", job["deliver"], "| stored in the chat", job.get("attach_to_session"), "| status", job["last_status"], "| delivery error", job.get("last_delivery_error"))
config = open(f"{H}/config.yaml").read()
guard = open(f"{H}/plugins/mac_tools_guard/__init__.py").read()
server = open("/Applications/MacTools.app/Contents/Resources/server.py").read()
print("live: previews off", '"disable_link_previews": true' in config, "| plugin", "def job_problem" in guard, "| server cuts answers", "MAX_ANSWER = 30_000" in server)
sent = [line for line in open(f"{H}/logs/agent.log", errors="replace") if f"Job '{job['id']}': delivered to" in line]
print("deliveries of the job in the log:", len(sent), "| to", collections.Counter(re.search(r"delivered to (\w+)", s)[1] for s in sent))
c = ro(f"{H}/state.db")
names = {}; seen = collections.Counter(); largest = 0; files = 0
[sid] = c.execute("select id from sessions where source='cron' and id in (select session_id from messages where content like '%Write the operator''s morning message%') order by started_at desc limit 1").fetchone()
for role, text, calls, key in c.execute("select role, content, tool_calls, tool_call_id from messages where session_id = ? order by id", (sid,)):
    text = text or ""
    for call in json.loads(calls) if role == "assistant" and calls else []:
        f = call["function"]
        names[call["id"]] = "+".join(sorted(set(re.findall(r"mcp__mac__\w+", f["arguments"])))) if f["name"] in ("tool_call",) else f["name"]
    if role == "tool":
        state = "refused by the plugin" if "may not read the Mac" in text or "may only call" in text or "At most 6" in text else "not available" if '"error"' in text[:700] else "answered"
        seen[names.get(key, "?").replace("mcp__mac__", ""), state] += 1
        largest = max(largest, len(text)); files += "<persisted-output>" in text
for (name, state), count in sorted(seen.items()):
    print(f"  {name}: {state} {count}")
print("largest answer", largest, "| answers written to a file", files)
newest = max(glob.glob(f"{H}/cron/output/{job['id']}/*"), key=os.path.getmtime)
answer = open(newest).read().split("## Response")[-1]
split = re.split(r"^\W*(" + "|".join(PARTS) + r")\W*$", answer, flags=re.M)
parts = {split[i]: [l for l in split[i + 1].splitlines() if l.strip()] for i in range(1, len(split), 2)}
print("message: characters", len(answer), "| links", len(re.findall(r"https?://|www\.|\]\(", answer)), "| lines in each part", {k: len(v) for k, v in parts.items()})
