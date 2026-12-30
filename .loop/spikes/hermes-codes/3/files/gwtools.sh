#!/bin/bash
# Each chat tool once in the running gateway, through its own API, which offers Hermes's default
# tools. Then which tools the live config gives a Telegram chat. Then a command of eleven minutes
# in one chat while the others go idle; WAIT=1 waits for it.
set -u
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
$M "WAIT=${WAIT:-0} bash -s" <<'E'
A=$(ls -td /opt/nomad/data/alloc/*/hermes | head -1)
D=$(mktemp -d /tmp/gwtools.XXXXXX); cd "$D"
(umask 077; printf 'header = "Authorization: Bearer %s"\n' "$(sed -n 's/^API_SERVER_KEY=//p' "$A/secrets/file.env")" >auth)
ask() {
  python3 -c 'import json,sys; print(json.dumps({"model":"hermes-agent","messages":[{"role":"user","content":sys.argv[1]}]}))' "$2" >"$1.json"
  curl -s -m "$3" -K auth -H 'Content-Type: application/json' -d @"$1.json" http://127.0.0.1:8642/v1/chat/completions |
    python3 -c 'import json,sys; print(json.load(sys.stdin)["choices"][0]["message"]["content"].replace("\n"," ")[:220])' >"$1.out" 2>&1
}
I=/opt/data/cache/images/gwtools-test.png
cat >image.swift <<'S'
import AppKit
let i = NSImage(size: NSSize(width: 400, height: 120)); i.lockFocus()
NSColor.white.setFill(); NSRect(x: 0, y: 0, width: 400, height: 120).fill()
("PLUM 482" as NSString).draw(at: NSPoint(x: 40, y: 35), withAttributes: [.font: NSFont.boldSystemFont(ofSize: 48), .foregroundColor: NSColor.black])
i.unlockFocus()
try! NSBitmapImageRep(data: i.tiffRepresentation!)!.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
S
swift image.swift "$I" 2>/dev/null
T0=$(date -u '+%Y-%m-%d %H:%M')
ask session_search "Use the session_search tool to search older chats for 'openviking'. Reply only: FOUND <number of sessions> or the exact error." 100 &
ask delegation "Use the delegate_task tool to have a subagent compute 17*23. Reply with its answer only, or the exact error." 100 &
ask todo "Use the todo tool to add the item 'check'. Then reply with the number of items in the list only, or the exact error." 100 &
ask vision "Use the vision_analyze tool on $I and reply only with the text in the image, or the exact error." 100 &
ask terminal "Use the terminal tool to run: echo short. Reply only with its output." 100 &
wait
echo "== in the running gateway"
for t in session_search delegation todo vision terminal; do echo "$t: $(cat $t.out)"; done
rm "$I"
echo "== what a Telegram chat gets, by Hermes's own rule on the live config"
cd /opt/nomad/hermes/0.23.4/src
export HOME=/opt/data HERMES_HOME=/opt/data PATH=/opt/nomad/hermes/0.23.4/src/.venv/bin:$PATH TZ=UTC
python - 2>/dev/null <<'P'
from hermes_cli.config import load_config
from hermes_cli.tools_config import _get_platform_tools
print(" ".join(sorted(_get_platform_tools(load_config(), "telegram"))))
P
echo "== voice, in a cron job of the running gateway, because its API leaves voice out"
hermes cron create 1m "Use the text_to_speech tool to say 'Hermes speaks on the MacBook'. Reply only with the path of the audio file, or the exact error." --name tts-check --deliver local --repeat 1 2>/dev/null | head -1
for i in $(seq 1 60); do
  F=$(grep -rl --include='*.md' 'Hermes speaks on the MacBook' /opt/data/cron/output 2>/dev/null | xargs ls -t 2>/dev/null | head -1)
  [ -n "$F" ] && [ -z "$(find "$F" -mmin +4)" ] && break; sleep 3
done
grep -v '^$' "$F" | tail -1 | cut -c1-200
cd "$D"
if [ "$WAIT" = 1 ]; then
  echo "== eleven minutes in one chat, while the chats above go idle and are closed"
  ask long "Run this with the terminal tool in the foreground with timeout 800: date +%s; sleep 660; date +%s; echo long-command-done. Reply only with its output, and say if it was moved to the background." 880
  cat long.out
  echo "idle chats closed meanwhile: $(awk -v t="$T0" '$1" "$2 >= t' /opt/data/logs/agent.log | grep -c 'Cleaned up inactive environment')"
fi
cd /tmp; rm -r "${D:?}"
E
