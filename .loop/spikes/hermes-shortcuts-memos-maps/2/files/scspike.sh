#!/bin/bash
# Can the session Hermes runs in use the shortcuts command, and can a system daemon?
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'M'
echo "Hermes's session $(sudo -n launchctl procinfo $(pgrep -f 'bin/hermes gateway run') 2>/dev/null | sed -n 's/.*session id = //p' | head -1); login session $(launchctl print gui/$(id -u) | sed -n 's/.*asid = //p' | head -1)"
W=$(mktemp -d /tmp/sc-try.XXXX); chmod 755 $W
printf '#!/bin/sh\necho "session type $(launchctl managername)"\nshortcuts list --folder-name Hermes --show-identifiers >/dev/null; echo "list exit $?"\nshortcuts run zz-none 2>&1 | tail -1; ls "$HOME/Library/Group Containers/group.com.apple.VoiceMemos.shared" 2>&1 | head -1 | cut -c1-120\n' > $W/t.sh; chmod +x $W/t.sh
plist() { cat <<P
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict><key>Label</key><string>sc-try</string><key>UserName</key><string>$(id -un)</string><key>ProgramArguments</key><array><string>$W/t.sh</string></array><key>RunAtLoad</key><true/><key>StandardOutPath</key><string>$W/$1</string><key>StandardErrorPath</key><string>$W/$1</string></dict></plist>
P
}
plist gui > $W/gui.plist; plist sys > $W/sys.plist; sudo -n chown root:wheel $W/sys.plist
launchctl bootstrap gui/$(id -u) $W/gui.plist; sudo -n launchctl bootstrap system $W/sys.plist; sleep 12
echo "-- login session"; cat $W/gui; echo "-- system daemon"; cat $W/sys
launchctl bootout gui/$(id -u)/sc-try 2>/dev/null; sudo -n launchctl bootout system/sc-try 2>/dev/null; sudo -n rm -rf $W
M
