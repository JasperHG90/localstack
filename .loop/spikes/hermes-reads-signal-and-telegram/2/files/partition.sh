#!/bin/bash
# On the Mac, in a keychain made for this: an item that one build of a self-signed app may read, asked for by the
# same build, by a second build with the same certificate, and by a program with another signature.
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
$M 'bash -s' <<'E'
set -u
W=$(mktemp -d /tmp/partition.XXXXXX); cd "$W"
before=(); while IFS= read -r l; do before+=("$l"); done < <(security list-keychains -d user | sed -E 's/^ *"(.*)"$/\1/')
trap 'security list-keychains -d user -s "${before[@]}"; security delete-keychain "$W/k.keychain-db" 2>/dev/null; cd /tmp; rm -r "${W:?}"' EXIT
cat >c.cnf <<'C'
[req]
distinguished_name = n
x509_extensions = u
prompt = no
[n]
CN = partition check
[u]
basicConstraints = critical, CA:false
keyUsage = critical, digitalSignature
extendedKeyUsage = critical, codeSigning
C
/usr/bin/openssl req -x509 -newkey rsa:2048 -nodes -days 30 -config c.cnf -keyout key.pem -out cert.pem 2>/dev/null
/usr/bin/openssl pkcs12 -export -inkey key.pem -in cert.pem -out id.p12 -passout pass:x
security create-keychain -p x "$W/k.keychain-db"; security unlock-keychain -p x "$W/k.keychain-db"
security import id.p12 -k "$W/k.keychain-db" -P x -T /usr/bin/codesign >/dev/null
security set-key-partition-list -S apple-tool:,apple: -s -k x "$W/k.keychain-db" >/dev/null
security list-keychains -d user -s "$W/k.keychain-db" "${before[@]}"
ID=$(/usr/bin/openssl x509 -in cert.pem -noout -fingerprint -sha1 | cut -d= -f2 | tr -d :)
cat >p.swift <<'S'
import Foundation
import Security
let build = "BUILD"
SecKeychainSetUserInteractionAllowed(false)
var chain: SecKeychain?
SecKeychainOpen(CommandLine.arguments[2], &chain)
let name = "partition check"
if CommandLine.arguments[1] == "add" {
  let q: [CFString: Any] = [kSecClass: kSecClassGenericPassword, kSecAttrService: name, kSecUseKeychain: chain!, kSecValueData: Data("secret".utf8)]
  print("build \(build) adds:", SecItemAdd(q as CFDictionary, nil))
} else {
  let q: [CFString: Any] = [kSecClass: kSecClassGenericPassword, kSecAttrService: name, kSecMatchSearchList: [chain!], kSecReturnData: true]
  var found: CFTypeRef?
  print("build \(build) reads:", SecItemCopyMatching(q as CFDictionary, &found), (found as? Data).map { String(decoding: $0, as: UTF8.self) } ?? "-")
}
S
for b in 1 2 other; do sed "s/BUILD/$b/" p.swift >$b.swift; swiftc $b.swift -o b$b 2>/dev/null; done
for b in 1 2; do codesign --force -i check.partition --sign "$ID" --keychain "$W/k.keychain-db" b$b 2>/dev/null; done
codesign --force -i check.partition --sign - bother 2>/dev/null
./b1 add "$W/k.keychain-db"; ./b1 read "$W/k.keychain-db"; ./b2 read "$W/k.keychain-db"; ./bother read "$W/k.keychain-db"
show() { security dump-keychain -a "$1" 2>/dev/null | awk -v n="$2" 'index($0,"\"svce\"<blob>=\"" n "\"") {on=1} on && /partition_id|description:/ {print "   ", substr($0,1,200)} /^keychain:/ && on {exit}' | sort -u; }
echo "== the item's lists:"; show "$W/k.keychain-db" "partition check"
echo "== Signal's own item:"; show ~/Library/Keychains/login.keychain-db "Signal Safe Storage"
H=$(codesign -dvvv b1 2>&1 | sed -n 's/^CDHash=//p')
for list in "teamid:U68MSDN6DR" "teamid:U68MSDN6DR,cdhash:$H"; do
  security set-generic-password-partition-list -S "$list" -s "partition check" -k x "$W/k.keychain-db" 2>&1 | grep -iE "partition|error|descr|requirement|/b1" | cut -c1-300
  echo "== partition list $(echo $list | cut -c1-40)"; for b in 1 2; do ./b$b read "$W/k.keychain-db"; done
done
E
