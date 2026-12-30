#!/bin/bash
# The live check of hermes-codes: builds and pushes from the sandbox, and one use of each chat
# tool with the live config. Makes the branch hermes/sandbox-check and deletes it again.
# Starts a command of eleven minutes too, whose result it leaves in /tmp/long.log on the Mac.
set -u
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
S=/tmp/claude-1000/s/239563633393/scratchpad
$M 'cat >/tmp/liverun-sandbox.sh' <"$S/livebuild.sh"
$M 'cat >/tmp/liverun.sh; bash /tmp/liverun.sh; rm /tmp/liverun.sh /tmp/liverun-sandbox.sh' <<'E'
set -u
A=$(ls -td /opt/nomad/data/alloc/*/hermes | head -1)
box() { ssh -i "$A/secrets/runtime_key" -o BatchMode=yes -p 2222 agent@127.0.0.1 "$@"; }
echo "== in the sandbox, over ssh as Hermes gets it"
box 'bash -l' </tmp/liverun-sandbox.sh

D=$(mktemp -d /tmp/liverun.XXXXXX)
cat >"$D/image.swift" <<'S'
import AppKit
let i = NSImage(size: NSSize(width: 400, height: 120)); i.lockFocus()
NSColor.white.setFill(); NSRect(x: 0, y: 0, width: 400, height: 120).fill()
("PLUM 482" as NSString).draw(at: NSPoint(x: 40, y: 35), withAttributes: [.font: NSFont.boldSystemFont(ofSize: 48), .foregroundColor: NSColor.black])
i.unlockFocus()
let png = NSBitmapImageRep(data: i.tiffRepresentation!)!.representation(using: .png, properties: [:])!
try! png.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
S
I=/opt/data/cache/images/liverun-test.png
swift "$D/image.swift" "$I" 2>/dev/null
export HOME=/opt/data HERMES_HOME=/opt/data TZ=UTC NOMAD_ALLOC_DIR="$(dirname "$A")/alloc" TERMINAL_MAX_FOREGROUND_TIMEOUT=900
export PATH=/opt/nomad/hermes/0.23.4/src/.venv/bin:/opt/nomad/hermes/0.23.4/node/bin:$PATH
cd "$D"
one() { hermes chat -Q --oneshot --max-turns 8 -t "$1" -q "$2" </dev/null 2>&1 | grep -v dotenv | grep . | head -1 | cut -c1-200 >"$D/$1.log"; }
one session_search "Use the session_search tool to search older chats for 'openviking'. Reply only: FOUND <number of sessions> or the error." &
one delegation "Use the delegate_task tool to have a subagent compute 17*23. Reply with its answer only, or the error." &
one todo "Use the todo tool to add the item 'check'. Then reply with the number of items in the list only, or the error." &
one vision "Use the vision_analyze tool on $I and reply only with the text in the image, or the error." &
one tts "Use the text_to_speech tool to say 'Hermes speaks on the MacBook'. Reply only with the path of the audio file, or the error." &
wait
echo "== chat tools, with the live config"
for t in session_search delegation todo vision tts; do echo "$t: $(cat "$D/$t.log")"; done
file "$(cat "$D/tts.log")" | cut -d: -f2
rm "$I"; cd /tmp; rm -r "${D:?}"
nohup hermes chat -Q --oneshot --max-turns 4 -t terminal -q "Run this with the terminal tool in the foreground with timeout 800: date +%s; sleep 660; date +%s; echo long-command-done. Reply only with its output, and say if it was moved to the background." </dev/null >/tmp/long.log 2>&1 &
E
gh api 'repos/JasperHG90/localstack/git/matching-refs/heads/hermes/' --jq '"hermes/ branches left on GitHub: \(length)"'
