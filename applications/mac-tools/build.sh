#!/bin/bash
# build.sh SOURCE KEYS DEST PYTHON: build DEST/MacTools.app from SOURCE and sign it. Its server
# runs with PYTHON.
#
# KEYS holds the signing certificate, made on the first run. macOS ties the permissions a person
# gave to that certificate, so a new one means every click again.
set -euo pipefail
source=$1 keys=$2 dest=$3 python=$4
# LibreSSL's openssl, whose PKCS#12 files `security` can read.
PATH=${MAC_TOOLS_BUILD_PATH:-/usr/bin:/bin:/usr/sbin:/sbin}
umask 077
stamp=MacTools.app/Contents/Resources/built-from
built_from() {
  echo "$python"
  cat "$source"/{main.swift,window.swift,server.py,Info.plist,build.sh} "$keys/cert.pem"
}
if [ -s "$keys/cert.pem" ] && [ "$(cat "$dest/$stamp" 2>/dev/null)" = "$(built_from | cksum)" ]; then
  exit 0
fi
work=$(mktemp -d)
keychain=$work/build.keychain-db
before=()
while IFS= read -r line; do before+=("$line"); done \
  < <(security list-keychains -d user | sed -E 's/^ *"(.*)"$/\1/')
restore() {
  security list-keychains -d user -s "${before[@]}"
  security delete-keychain "$keychain" 2>/dev/null || true
  rm -r "${work:?}"
}
trap restore EXIT

if [ ! -s "$keys/cert.pem" ]; then
  mkdir -p "$keys"
  cat >"$work/cert.cnf" <<'C'
[req]
distinguished_name = name
x509_extensions = use
prompt = no
[name]
CN = MacTools signing
[use]
basicConstraints = critical, CA:false
keyUsage = critical, digitalSignature
extendedKeyUsage = critical, codeSigning
C
  openssl req -x509 -newkey rsa:2048 -nodes -days 7300 -config "$work/cert.cnf" \
    -keyout "$keys/key.pem" -out "$work/cert.pem" 2>/dev/null
  mv "$work/cert.pem" "$keys/cert.pem"
fi

app=$work/MacTools.app/Contents
mkdir -p "$app/MacOS" "$app/Resources"
swiftc -O "$source"/{main,window}.swift -o "$app/MacOS/MacTools"
sed "s|<string>PYTHON</string>|<string>$python</string>|" "$source/Info.plist" >"$app/Info.plist"
cp "$source/server.py" "$app/Resources/server.py"
built_from | cksum >"$work/$stamp"

openssl pkcs12 -export -inkey "$keys/key.pem" -in "$keys/cert.pem" \
  -out "$work/id.p12" -passout pass:build
security create-keychain -p build "$keychain"
security unlock-keychain -p build "$keychain"
security import "$work/id.p12" -k "$keychain" -P build -T /usr/bin/codesign >/dev/null
security set-key-partition-list -S apple-tool:,apple: -s -k build "$keychain" >/dev/null
# codesign finds a certificate only in a keychain of the search list.
security list-keychains -d user -s "$keychain" "${before[@]}"
identity=$(openssl x509 -in "$keys/cert.pem" -noout -fingerprint -sha1 | cut -d= -f2 | tr -d :)
codesign --force --sign "$identity" --keychain "$keychain" "$work/MacTools.app"
codesign --verify --strict "$work/MacTools.app"

chmod -R go+rX "$work/MacTools.app"
rm -rf "${dest:?}/MacTools.app"
mv "$work/MacTools.app" "$dest/MacTools.app"
echo built
