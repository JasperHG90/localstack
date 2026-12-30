#!/bin/bash
# Runs on the MacBook against ~/hermes-rig: do Hermes 0.23.4 and its native parts work together?
B=$HOME/hermes-rig; cd $B/src; export HOME=$B/home HERMES_HOME=$B/home/.hermes PATH=$B/dl/node-v26.12.1-darwin-x64/bin:$B/src/.venv/bin:$PATH
python -c 'import platform; print("python", platform.python_version(), platform.machine(), platform.mac_ver()[0])'
for m in telegram mcp aiohttp; do python -c "import $m" && echo "import $m ok"; done
say -o $B/t.aiff "Remind me tomorrow to buy milk."; python -I $B/conv.py $B/t.aiff $B/note.ogg
python -c "
import hermes_bootstrap
from plugins.memory import load_memory_provider as l
print('memory', type(l('openviking_tools')).__name__)
from tools.transcription_tools import transcribe_audio
print('voice', transcribe_audio('$B/note.ogg'))" 2>&1 | tail -2
HERMES_WEB_DIST=$B/web HERMES_TUI_DIR=$B/tui hermes dashboard --host 127.0.0.1 --port 9119 --no-open > $B/dash.log 2>&1 & D=$!
hermes gateway run > $B/gw.log 2>&1 & G=$!
sleep 15; curl -s -m 4 -o /dev/null -w "dashboard %{http_code}\n" http://127.0.0.1:9119/
kill -0 $G && echo "gateway runs, $(ps -o rss= -p $G) KB"; kill $D $G; wait 2>/dev/null
for h in openviking-api agentgateway; do curl -s -o /dev/null -m 6 -w "$h %{http_code}\n" https://$h.lab.orangecluster.nl/health; done
