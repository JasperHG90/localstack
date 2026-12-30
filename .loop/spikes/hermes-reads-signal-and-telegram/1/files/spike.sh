#!/bin/bash
# On the Mac: do the two libraries load, does the key question fail at once, and does a database made with
# Signal's key format open read-only?
S=/tmp/claude-1000/s/239563633393/scratchpad/sigtry
M="ssh -i /home/vscode/workspace/.ssh/id_rsa -o BatchMode=yes -o LogLevel=ERROR localstack@192.168.2.32"
$M 'mkdir -p /tmp/sigtry; cat >/tmp/sigtry/key.swift' <"$S/key.swift"
$M 'bash -s' <<'E'
cd /tmp/sigtry; H=/opt/nomad/hermes/0.23.4
swiftc key.swift -o key 2>/dev/null
echo "== the key, with no person at the screen"; time ./key
echo "== the libraries"
UV_CACHE_DIR=$PWD/c $H/uv/uv venv -q --python $H/src/.venv/bin/python v
UV_CACHE_DIR=$PWD/c $H/uv/uv pip install -q --python v/bin/python --only-binary sqlcipher3 sqlcipher3==0.7.0 telethon==1.46.0
v/bin/python - <<'P'
import os, pathlib, sqlcipher3, telethon
print("sqlcipher3", sqlcipher3.sqlite_version, "telethon", telethon.__version__)
key = os.urandom(32).hex()
db = sqlcipher3.connect("t.db"); db.execute(f"""pragma key = "x'{key}'" """); db.execute("pragma journal_mode = wal"); db.execute("create table m (t)"); db.execute("insert into m values ('hello')"); db.commit()
ro = sqlcipher3.connect(pathlib.Path("t.db").absolute().as_uri() + "?mode=ro", uri=True); ro.execute(f"""pragma key = "x'{key}'" """)
print("read-only, while the writer is open:", ro.execute("select t from m").fetchall())
real = pathlib.Path.home() / "Library/Application Support/Signal/sql/db.sqlite"
print("Signal's own database:", real.stat().st_size, "bytes, plain:", real.read_bytes()[:15] == b"SQLite format 3")
P
cd /tmp; rm -r /tmp/sigtry
E
