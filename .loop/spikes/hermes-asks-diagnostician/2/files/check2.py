from hermes_cli.plugins import discover_plugins
discover_plugins()
import model_tools, json
ts=["cronjob","diagnostician","file","memory","skills","terminal","web"]
d=model_tools.get_tool_definitions(ts, quiet_mode=True)
print([t["function"]["name"] for t in d])
for t in d:
    if t["function"]["name"].startswith("tool_"): print(json.dumps(t)[:1500])
for q in (["diagnostician"],["a2a cluster maintainer agent"],["ask what is wrong with the cluster"]):
    print(q, str(model_tools.handle_function_call("tool_search", {"queries":q}, task_id="t", enabled_toolsets=ts))[:700])
