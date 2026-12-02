"""Write sanitize_golden.json and pyword_table.go from OpenViking's own rule.

Runs normalize_storage_target_uri (openviking/utils/path_safety.py) inside the
OpenViking image the cluster runs, over every key in real_keys.txt (the
bucket's key names with private words hidden, see anonymize_keys.py) mapped to
its viking:// URI the way the consumer maps prefixes, plus edge cases where
Python and Go differ. TestStorageNameMatchesOpenViking checks the Go port
against every entry. pyword_table.go holds the code points Python's `\\w`
matches in the image, so the Go port follows Python's Unicode version, not
Go's. Run it from applications/ov-sync-consumer with
`just golden`; it needs docker and the image.
"""

import json
import pathlib
import subprocess
import sys

IMAGE = "ghcr.io/jasperhg90/openviking:v0.5.6-2"
HERE = pathlib.Path(__file__).resolve().parent

# The prefix map of nomad_job.ov_sync_consumer in
# deployments/applications/services.tf.
PREFIXES = {
    "JasperHG90/localstack/": "viking://user/jasper/resources/projects/localstack/",
    "JasperHG90/loop-engineering-harness/": "viking://user/jasper/resources/projects/loop-engineering-harness/",
    "JasperHG90/local/": "viking://user/jasper/resources/local/",
}

ROOT = "viking://user/jasper/resources/projects/edge/"

LONG = "a" * 30 + " " + "b" * 30 + ".pdf"
EDGE = [
    # Code points, not bytes: 60 two-byte letters cut at 50 code points.
    "é" * 30 + " " + "é" * 30 + ".md",
    "café menu.pdf",
    "Отчёт за год.pdf",
    "会议 记录.md",
    "会议　记录.md",
    "تقرير سنوي.pdf",
    "한국어 문서.md",
    "ひらがな カタカナ.md",
    "\U00020000 ext b.md",
    "📄 notes.md",
    "é combining.md",
    "x² squared.md",
    "Ⅻ roman.md",
    "½ cup.md",
    "１２３ fullwidth.md",
    "times × sign.md",
    "ʰ modifier ˀ.md",
    # Whitespace Python's isspace sees and Go's unicode.IsSpace may not.
    "nbsp name.md",
    "ideographic　space.md",
    "fs\u001cname.md",
    "gs\u001dname.md",
    "rs\u001ename.md",
    "us\u001fname.md",
    "nel\u0085name.md",
    "ogham name.md",
    "en quad.md",
    "line sep.md",
    "para sep.md",
    "narrow nbsp.md",
    "math space.md",
    "tab\tname.md",
    "vt\u000bname.md",
    "ff\u000cname.md",
    "cr\rname.md",
    "lf\nname.md",
    # Not whitespace in either, so the segment stays as it is.
    "zwsp​name.md",
    "mongolian᠎name.md",
    "bom﻿name.md",
    "ctrl\u0001name.md",
    # Whitespace at the ends: the whole URI is stripped first.
    "notes.md ",
    "notes.md\t",
    "trail ",
    " lead space.md",
    # Runs, ends and cuts.
    "a   b.md",
    "a _ b.md",
    "a - b.md",
    "Team _ Metrics.pdf",
    "Team Metrics.pdf",
    "__a b__.md",
    "...x y...",
    " .hidden file.md",
    "( ).md",
    " () ",
    "x" * 49 + " y.md",
    "x" * 48 + " y.md",
    "x" * 47 + " y.md",
    "y" * 49 + " _z.md",
    LONG,
    "[ABC-1234] Shipping the quarterly report - TEAM BOARD.pdf",
    "Week 1- Kickoff.md",
    # Win32 device names.
    "con.pdf",
    " con.pdf",
    "con .pdf",
    "aux file.md",
    " aux",
    "nul .md",
    "com1 .txt",
    "LPT9 ",
    " lpt1.txt.bak",
    "prn .md",
    "COM10 x.md",
    # No whitespace: left byte for byte.
    "odd+[x]&y:z#1,2.png",
    "+" * 150 + ".jsonl",
    "plain-name_v1.2.md",
    "dir/sub dir/x.md",
    "My Docs/Week 1- Kickoff.md",
    "a//b c.md",
    "a/./b c.md",
    "sub dir /x y.md",
    # OpenViking refuses these, so the port must too.
    "what? now.md",
    "a/../b c.md",
    "back\\slash x.md",
    "enc%2Fslash x.md",
    "enc%2e%2e",
    "enc%5c x.md",
    "%41 b.md",
    "bad%zz pct.md",
    # Letters added after Unicode 15.1, which the image's Python lacks.
    "new\u088f letter.md",
    "new\u0c5c letter.md",
    "new\ua7cb letter.md",
    "new\U000105c0 letter.md",
    "new\U00031350 letter.md",
]

PY = r"""
import json, sys
from openviking.utils.path_safety import normalize_storage_target_uri
out = []
for uri in json.load(sys.stdin):
    try:
        out.append({"uri": uri, "stored": normalize_storage_target_uri(uri)})
    except Exception as e:
        out.append({"uri": uri, "error": type(e).__name__ + ": " + str(e)})
json.dump(out, sys.stdout)
"""


WORD_PY = r"""
import re, sys, json, unicodedata
w = re.compile(r"\w")
out, start = [], None
for c in range(sys.maxunicode + 2):
    ok = c <= sys.maxunicode and bool(w.match(chr(c)))
    if ok and start is None:
        start = c
    if not ok and start is not None:
        out.append((start, c - 1))
        start = None
json.dump({"unicode": unicodedata.unidata_version, "ranges": out}, sys.stdout)
"""


def python(code: str, stdin: str = "") -> str:
    run = subprocess.run(
        ["docker", "run", "--rm", "-i", "--entrypoint", "python", IMAGE, "-I", "-c", code],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )
    if run.returncode != 0:
        sys.exit(run.stderr)
    return run.stdout


def write_word_table() -> None:
    word = json.loads(python(WORD_PY))
    lines = [
        "// Code generated by testdata/gen_sanitize_golden.py; DO NOT EDIT.",
        "",
        "package consumer",
        "",
        f"// pyWord is every code point Python's `\\w` matches in {IMAGE},",
        f"// whose Python has Unicode {word['unicode']}, as inclusive ranges.",
        "var pyWord = [][2]rune{",
    ]
    lines += [f"\t{{{lo:#x}, {hi:#x}}}," for lo, hi in word["ranges"]]
    lines.append("}")
    (HERE.parent / "pyword_table.go").write_text("\n".join(lines) + "\n")


def inputs() -> list[str]:
    uris = []
    for key in (HERE / "real_keys.txt").read_text().splitlines():
        for prefix, root in PREFIXES.items():
            if key.startswith(prefix):
                uris.append(root + key[len(prefix) :])
                break
    uris += [ROOT + name for name in EDGE]
    return list(dict.fromkeys(uris))


def main() -> None:
    write_word_table()
    cases = json.loads(python(PY, json.dumps(inputs())))
    table = {
        "generated_by": "testdata/gen_sanitize_golden.py",
        "image": IMAGE,
        "function": "openviking.utils.path_safety.normalize_storage_target_uri",
        "cases": cases,
    }
    path = HERE / "sanitize_golden.json"
    path.write_text(json.dumps(table, indent=1, ensure_ascii=True) + "\n")
    print(f"{len(table['cases'])} cases written to {path}")


if __name__ == "__main__":
    main()
