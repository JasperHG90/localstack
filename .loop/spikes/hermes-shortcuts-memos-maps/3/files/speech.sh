#!/bin/bash
# How long does transcribe.py take for 10 minutes of speech on the Mac, and how much text is it? Speech made by `say`.
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M'
D=$(mktemp -d); cd $D; H=/opt/nomad/hermes/1.1.2; ls $H/bin | tr '\n' ' '; echo
for i in $(seq 25); do echo "Part $i. The tide comes in twice a day, and the harbour fills with small boats. A baker opens the shop at six and puts the bread in the window. Two gardeners plant beans along the wall, and a teacher counts the children before the bus leaves for the museum."; done > t.txt
say -o s.aiff -f t.txt; afinfo s.aiff | grep "estimated duration"
P=$H/src/.venv/bin/python; T=$(ls $H/bin/transcribe.py)
s=$(date +%s); $P $T s.aiff out.txt 2>/dev/null; echo "exit $? took $(( $(date +%s)-s )) s, $(wc -c < out.txt) characters, sentences with 'baker': $(grep -o -i baker out.txt | wc -l) of 25"
cd /; rm -rf $D
M
