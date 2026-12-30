#!/bin/bash
# On the MacBook: sign two versions of a small app with a self-made certificate, and compare
# the identity macOS stores with a permission. Asks for no permission. Works in its own folder.
set -u
ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32 'bash -s' <<'E'
set -u
D=$(mktemp -d /tmp/signspike.XXXXXX); cd "$D"
cat >cert.cnf <<'C'
[req]
distinguished_name=dn
x509_extensions=ext
prompt=no
[dn]
CN=apple-tools signing test
[ext]
basicConstraints=critical,CA:false
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,codeSigning
C
/usr/bin/openssl req -x509 -newkey rsa:2048 -nodes -keyout k.pem -out c.pem -days 3650 -config cert.cnf 2>/dev/null
/usr/bin/openssl pkcs12 -export -inkey k.pem -in c.pem -out id.p12 -passout pass:test
KC="$D/test.keychain-db"
security create-keychain -p test "$KC"; security unlock-keychain -p test "$KC"
security import id.p12 -k "$KC" -P test -T /usr/bin/codesign 2>&1 | tail -1
security set-key-partition-list -S apple-tool:,apple: -s -k test "$KC" >/dev/null 2>&1
security list-keychains -d user | tr -d ' "' >before.txt
trap 'security list-keychains -d user -s $(cat "$D/before.txt")' EXIT
security list-keychains -d user -s "$KC" $(cat before.txt)
H=$(/usr/bin/openssl x509 -in c.pem -noout -fingerprint -sha1 | cut -d= -f2 | tr -d :)
cat >main.swift <<'S'
import Foundation
@_silgen_name("responsibility_spawnattrs_setdisclaim")
func setDisclaim(_ a: UnsafeMutablePointer<posix_spawnattr_t?>, _ d: Int32) -> Int32
@_silgen_name("responsibility_get_pid_responsible_for_pid")
func responsible(_ p: pid_t) -> pid_t
if CommandLine.arguments.count < 2 {
  var a: posix_spawnattr_t?
  posix_spawnattr_init(&a); _ = setDisclaim(&a, 1)
  posix_spawnattr_setflags(&a, Int16(POSIX_SPAWN_SETEXEC))
  var v: [UnsafeMutablePointer<CChar>?] = [strdup(CommandLine.arguments[0]), strdup("inner"), nil]
  posix_spawn(nil, CommandLine.arguments[0], nil, &a, &v, environ); exit(9)
}
if CommandLine.arguments[1] == "inner" {
  print("disclaimed, responsible for itself:", responsible(getpid()) == getpid())
  let p = Process(); p.executableURL = URL(fileURLWithPath: "/bin/sh")
  p.arguments = ["-c", "\"\(CommandLine.arguments[0])\" child \(getpid())"]
  try! p.run(); p.waitUntilExit()
} else { print("a program started below it counts as the app:", responsible(getpid()) == pid_t(CommandLine.arguments[2])!) }
S
for V in 1 2; do
  mkdir -p v$V/T.app/Contents/MacOS
  sed "s/disclaimed,/v$V disclaimed,/" main.swift >v$V/main.swift
  swiftc -O v$V/main.swift -o v$V/T.app/Contents/MacOS/t || exit 1
  printf '<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundleIdentifier</key><string>nl.orangecluster.signtest</string><key>CFBundleExecutable</key><string>t</string><key>CFBundlePackageType</key><string>APPL</string></dict></plist>' >v$V/T.app/Contents/Info.plist
  codesign -f -s "$H" --keychain "$KC" v$V/T.app 2>&1 | tail -1
  codesign -d -r- v$V/T.app 2>/dev/null | sed "s/$H/CERT/I;s/^/v$V /"
  codesign -dv v$V/T.app 2>&1 | grep '^CDHash' | cut -c1-20
  v$V/T.app/Contents/MacOS/t
done
codesign -d -r- v1/T.app 2>/dev/null | sed 's/^# //; s/^designated => //' >req.txt
codesign --verify -R="$(cat req.txt)" v2/T.app && echo "version 2 meets version 1's requirement"
security list-keychains -d user -s $(cat before.txt)
trap - EXIT
security delete-keychain "$KC"
security list-keychains -d user | tr -d ' "' | diff before.txt - && echo "keychain list as before"
rm -r "${D:?}"
E
