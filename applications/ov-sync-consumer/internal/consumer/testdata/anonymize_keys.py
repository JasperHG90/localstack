"""Write real_keys.txt from a list of ov-sync bucket keys, with names hidden.

The repository is public and the bucket holds private paths, so the real list
stays outside it. Usage, from applications/ov-sync-consumer:

    python3 -I internal/consumer/testdata/anonymize_keys.py REAL_KEYS_FILE

Each run of ASCII letters or digits after the mapped prefix becomes a
pseudo-word of the same length and character classes, case kept, from an
HMAC of the run. Every other character, every file extension and the folder
and file names the consumer's junk filter reads stay as they are, so each
key keeps where OpenViking puts it, whether it changes, how long each
segment is, whether the cut drops the extension, and whether it is junk.
The script checks all of that against OpenViking's own function in its
image and refuses to write a list that differs. The HMAC key comes from
OV_SYNC_ANON_KEY, or is random, so the mapping cannot be rebuilt by
guessing words.
"""

import hashlib
import hmac
import json
import os
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gen_sanitize_golden import PREFIXES, python  # noqa: E402
OWNER = "JasperHG90"
PUBLIC_REPOS = {"localstack", "loop-engineering-harness", "local"}
# Names isJunk and Resolve read, and the files the replay test leaves blank.
# They are public names, kept so junk status and blank files do not change.
KEEP = {
    ".claude", ".terraform", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "node_modules", ".venv", ".git", ".DS_Store", "Thumbs.db", "desktop.ini", "_state",
    "__init__.py", ".gitkeep", "py.typed",
}
DEVICES = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)}
RUN = re.compile(r"[A-Za-z0-9]+")
LETTERS = "abcdefghijklmnopqrstuvwxyz"
JUNK = re.compile(
    r"(^|/)(\.claude|\.terraform|__pycache__|\.pytest_cache|\.mypy_cache|\.ruff_cache|node_modules|\.venv|\.git)/"
    r"|(^|/)(\.DS_Store|\._[^/]*|(?i:thumbs\.db|desktop\.ini))$|(?i:\.(pyc|pyo|jsonl|log))$|^[^/]+/[^/]+/_state(/|$)"
)


class Words:
    """A one-to-one map from each original run to its pseudo-word."""

    def __init__(self, key: bytes) -> None:
        self.key = key
        self.seen: dict[str, str] = {}
        self.used: set[str] = set()

    def __call__(self, run: str) -> str:
        if run in self.seen:
            return self.seen[run]
        for n in range(1000):
            word = self._make(run, n)
            if word not in self.used and word != run and word.upper() not in DEVICES:
                break
        self.seen[run] = word
        self.used.add(word)
        return word

    def _make(self, run: str, n: int) -> str:
        stream = b""
        block = 0
        while len(stream) < len(run):
            stream += hmac.new(self.key, f"{n}:{block}:{run}".encode(), hashlib.sha256).digest()
            block += 1
        out = []
        for ch, b in zip(run, stream):
            if ch.isdigit():
                out.append(str(b % 10))
            else:
                letter = LETTERS[b % 26]
                out.append(letter.upper() if ch.isupper() else letter)
        return "".join(out)


def hide_segment(seg: str, words: Words, last: bool) -> str:
    if seg in KEEP:
        return seg
    stem, ext = seg, ""
    if last and "." in seg:
        cut = seg.rindex(".")
        stem, ext = seg[:cut], seg[cut:]
    return RUN.sub(lambda m: words(m.group()), stem) + ext


def hide(key: str, words: Words) -> str:
    parts = key.split("/")
    head = 2 if parts[0] == OWNER and len(parts) > 2 else 0
    if head and parts[1] not in PUBLIC_REPOS:
        parts[1] = words(parts[1])
    rest = parts[head:]
    return "/".join(parts[:head] + [hide_segment(s, words, i == len(rest) - 1) for i, s in enumerate(rest)])


def uri(key: str) -> str | None:
    for prefix, root in PREFIXES.items():
        if key.startswith(prefix):
            return root + key[len(prefix) :]
    return None


def shape(raw: str, stored: str) -> tuple[bool, list[int], bool]:
    """Whether OpenViking renames it, its segment lengths, whether the cut drops the extension."""
    last = raw.rsplit("/", 1)[-1]
    ext = last[last.rindex(".") :] if "." in last else ""
    return raw != stored, [len(s) for s in stored.split("/")], bool(ext) and not stored.endswith(ext)


NORMALIZE = r"""
import json, sys
from openviking.utils.path_safety import normalize_storage_target_uri as n
out = {}
for u in json.load(sys.stdin):
    try:
        out[u] = n(u)
    except Exception as e:
        out[u] = "ERROR " + type(e).__name__
json.dump(out, sys.stdout)
"""


def check(real: list[str], hidden: list[str]) -> int:
    if len(set(hidden)) != len(real):
        sys.exit("anonymized keys collide")
    pairs = [(uri(r), uri(h)) for r, h in zip(real, hidden)]
    stored = json.loads(python(NORMALIZE, json.dumps([u for p in pairs for u in p if u])))
    renamed = 0
    for (r, h), rk, hk in zip(pairs, real, hidden):
        if (r is None) != (h is None) or bool(JUNK.search(rk)) != bool(JUNK.search(hk)):
            sys.exit(f"line {real.index(rk) + 1}: mapping or junk status changed")
        if r is None:
            continue
        if shape(r, stored[r]) != shape(h, stored[h]):
            sys.exit(f"line {real.index(rk) + 1}: OpenViking treats the anonymized key differently")
        renamed += r != stored[r]
    if len({stored[h] for _, h in pairs if h}) != len({stored[r] for r, _ in pairs if r}):
        sys.exit("anonymizing changed which keys collide")
    return renamed


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    real = [k for k in pathlib.Path(sys.argv[1]).read_text().splitlines() if k]
    key = os.environ.get("OV_SYNC_ANON_KEY", "").encode() or os.urandom(32)
    words = Words(key)
    hidden = [hide(k, words) for k in real]
    renamed = check(real, hidden)
    (HERE / "real_keys.txt").write_text("\n".join(hidden) + "\n")
    print(f"{len(hidden)} keys written, {renamed} renamed by OpenViking, same as the real list")


if __name__ == "__main__":
    main()
