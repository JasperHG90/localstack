#!/bin/bash
# On the Mac, in a keychain made for this: an item that one build of a self-signed app may read, asked for by the
# same build, by a second build with the same certificate, and by a program with another signature.
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
$M 'bash -s' <<'E'
set -u
W=$(mktemp -d /tmp/partition.XXXXXX); cd "$W"
K=~/Library/Keychains/partition-check.keychain-db; [ -e "$K" ] && exit 1
before=(); while IFS= read -r l; do before+=("$l"); done < <(security list-keychains -d user | sed -E 's/^ *"(.*)"$/\1/')
trap 'security list-keychains -d user -s "${before[@]}"; security delete-keychain "$K" 2>/dev/null; cd /tmp; rm -r "${W:?}"' EXIT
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
security create-keychain -p x "$K"; security unlock-keychain -p x "$K"
security import id.p12 -k "$K" -P x -T /usr/bin/codesign >/dev/null
security set-key-partition-list -S apple-tool:,apple: -s -k x "$K" >/dev/null
security list-keychains -d user -s "$K" "${before[@]}"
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
for b in 1 2; do codesign --force -i check.partition --sign "$ID" --keychain "$K" b$b 2>/dev/null; done
codesign --force -i check.partition --sign - bother 2>/dev/null
./b1 add "$K"; ./b1 read "$K"; ./b2 read "$K"; ./bother read "$K"
H=$(codesign -dvvv b1 2>&1 | sed -n 's/^CDHash=//p')
for list in "teamid:U68MSDN6DR" "cdhash:$H" "teamid:U68MSDN6DR,cdhash:$H"; do
  security set-generic-password-partition-list -S "$list" -s "partition check" -k x "$K" 2>&1 | grep -iE "partition|error|descr|requirement|/b1" | cut -c1-300
  echo "== partition list $(echo $list | cut -c1-40)"; for b in 1 2; do ./b$b read "$K"; done
done
E
