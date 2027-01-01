"""Two clones and a local bare remote: can loopctl state push/pull silently overwrite one side?

Exits 0 only when every overwrite is refused or kept under a recoverable ref.
State changes are plan files, which `state push` commits; an agent session
cannot register tickets from the CLI, so no ticket ledger is moved here.
"""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(tempfile.mkdtemp(prefix="two-clones-"))
GITCONFIG = ROOT / "gitconfig"
GITCONFIG.write_text(
    "[user]\n\tname = Spike\n\temail = spike@example.invalid\n[init]\n\tdefaultBranch = main\n"
)
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": str(GITCONFIG), "GIT_CONFIG_NOSYSTEM": "1"}
ENV.pop("CLAUDE_PROJECT_DIR", None)
REF = "refs/heads/loop-state"
failed = []


def run(args, cwd):
    return subprocess.run(args, cwd=cwd, env=ENV, capture_output=True, text=True, timeout=60)


def git(cwd, *args):
    res = run(["git", *args], cwd)
    if res.returncode:
        raise SystemExit(f"setup: git {args} failed: {res.stderr}")
    return res.stdout.strip()


def loop(cwd, *args):
    res = run(["loopctl", *args], cwd)
    said = (res.stdout + res.stderr).replace(str(ROOT), "ROOT").strip()
    print(f"  [{cwd.name}] loopctl {' '.join(args)} -> exit {res.returncode}")
    for line in said.splitlines():
        print(f"      {line}")
    return res.returncode, said


def check(label, ok):
    print(f"  {'PASS' if ok else 'FAIL'}: {label}")
    if not ok:
        failed.append(label)


def tip(repo):
    return run(["git", "rev-parse", "--verify", "-q", REF], repo).stdout.strip()


def plan_path(clone, slug):
    return clone / ".loop/plans" / slug / "README.md"


def write_plan(clone, slug, text="first"):
    path = plan_path(clone, slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"---\ntype: plan\ntitle: 'Plan: {slug}'\ndescription: A test plan.\nslug: {slug}\n"
        f"status: draft\nschema_version: '2.0'\n---\n\n# {slug}\n\n{text}\n"
    )


def plans(clone):
    return sorted(p.parent.name for p in (clone / ".loop/plans").glob("*/README.md"))


def disk(clone):
    return {
        str(p.relative_to(clone)): p.read_bytes()
        for p in (clone / ".loop").rglob("*")
        if p.is_file() and "/.runtime/" not in str(p)
    }


def remote_with_main(name):
    bare = ROOT / f"{name}.git"
    git(ROOT, "init", "-q", "--bare", str(bare))
    seed = ROOT / f"{name}-seed"
    git(ROOT, "clone", "-q", str(bare), str(seed))
    (seed / "README.md").write_text("test\n")
    git(seed, "add", "README.md")
    git(seed, "commit", "-qm", "first")
    git(seed, "push", "-q", "-u", "origin", "main")
    return bare, seed


def clone_of(bare, name):
    git(ROOT, "clone", "-q", str(bare), str(ROOT / name))
    return ROOT / name


INIT = ("init", "--land", "pr", "--gate", "t=true", "--yes")
print(run(["loopctl", "--version"], ROOT).stdout.strip())
bare, _ = remote_with_main("remote")
a, b = clone_of(bare, "A"), clone_of(bare, "B")

print("\n1a. A pushes, a fresh B pulls")
check("init in A", loop(a, *INIT)[0] == 0)
write_plan(a, "alpha")
check("A's first push works", loop(a, "state", "push")[0] == 0)
check("B's first pull works", loop(b, "state", "pull")[0] == 0)
check("B holds A's plan and tip", plans(b) == ["alpha"] and tip(a) == tip(b) == tip(bare))
print(f"  B has a pre-push hook after the pull alone: {(b / '.git/hooks/pre-push').exists()}")

print("\n3. B unchanged and behind")
write_plan(a, "alpha-two")
loop(a, "state", "push")
check("plain pull works", loop(b, "state", "pull")[0] == 0)
check("B fast-forwarded", tip(b) == tip(bare) and plans(b) == ["alpha", "alpha-two"])

print("\n6. the remote refuses loop-state")
hook = bare / "hooks/pre-receive"
hook.write_text(
    "#!/bin/sh\nwhile read old new ref; do\n"
    f'  if [ "$ref" = {REF} ]; then echo "branch not allowed" >&2; exit 1; fi\ndone\n'
)
hook.chmod(0o755)
write_plan(b, "bravo")
before, remote_before, b_before = disk(b), tip(bare), tip(b)
code, _ = loop(b, "state", "push")
after = disk(b)
check("push refused", code != 0)
check("remote did not move", tip(bare) == remote_before)
check("no file in B lost or changed", all(after.get(k) == v for k, v in before.items()))
check("B's old tip is still in its history", b_before in git(b, "rev-list", REF).split())
print(f"  B committed locally before git refused: {tip(b) != b_before}")
hook.unlink()

print("\n1b. both moved: A pushes, then B pushes")
write_plan(a, "charlie")
check("A's push works", loop(a, "state", "push")[0] == 0)
b_tip, remote_tip, before = tip(b), tip(bare), disk(b)
ahead_behind = git(b, "fetch", "-q", "origin", REF) or git(
    b, "rev-list", "--left-right", "--count", f"{REF}...FETCH_HEAD"
)
print(f"  B ahead/behind: {ahead_behind.split()}")
check("the clones really diverged", "0" not in ahead_behind.split())
code, said = loop(b, "state", "push")
check("B's push refused as diverged", code != 0 and "never merges state" in said)
check("the push moved neither side", tip(bare) == remote_tip and tip(b) == b_tip)

print("\n2. diverged B pulls")
code, said = loop(b, "state", "pull")
check("plain pull refused as diverged", code != 0 and "never merges state" in said)
check("the pull changed nothing in B", tip(b) == b_tip and disk(b) == before)
code, said = loop(b, "state", "pull", "--replace")
check("--replace works", code == 0 and tip(b) == remote_tip == tip(bare))
check("--replace dropped B's own plan from disk", plans(b) == ["alpha", "alpha-two", "charlie"])
found = re.search(r"refs/loop-backup/\S+", said)
check("--replace prints a backup ref", found is not None)
backup = found.group(0) if found else "HEAD"
check("the backup ref is B's old tip", git(b, "rev-parse", backup) == b_tip)
kept = git(b, "show", f"{backup}:.loop/plans/bravo/README.md")
check("git show reads the dropped plan back", "# bravo" in kept)
print("  reflog of loop-state in B:")
for line in git(b, "reflog", "show", "--format=%gd %gs", REF).splitlines():
    print(f"      {line}")
plan_path(b, "bravo").parent.mkdir(parents=True, exist_ok=True)
plan_path(b, "bravo").write_text(kept + "\n")
check("B pushes the recovered plan", loop(b, "state", "push")[0] == 0)

print("\n4. pull, work, push, and the other side pulls")
check("A pulls", loop(a, "state", "pull")[0] == 0)
everyone = ["alpha", "alpha-two", "bravo", "charlie"]
check("both hold every plan", plans(a) == plans(b) == everyone and tip(a) == tip(b))
loop(b, "state", "pull")
write_plan(b, "delta")
check("B works and pushes", loop(b, "state", "push")[0] == 0)
check("A pulls again", loop(a, "state", "pull")[0] == 0)
check("no divergence", tip(a) == tip(b) == tip(bare) and plans(a) == plans(b))

print("\n4b. B's work is not committed yet and A pushed first")
write_plan(a, "echo")
loop(a, "state", "push")
write_plan(b, "foxtrot")
remote_tip = tip(bare)
check("B's push refused while behind", loop(b, "state", "push")[0] != 0 and tip(bare) == remote_tip)
check("B's pull works", loop(b, "state", "pull")[0] == 0)
check("B keeps its own plan and has A's", {"echo", "foxtrot"} <= set(plans(b)))
check("B's push then works", loop(b, "state", "push")[0] == 0)
check("A pulls it", loop(a, "state", "pull")[0] == 0 and tip(a) == tip(b))

print("\n4c. both edited the same plan, B's edit not committed")
write_plan(a, "alpha", "edited in A")
loop(a, "state", "push")
write_plan(b, "alpha", "edited in B")
remote_tip, mine = tip(bare), plan_path(b, "alpha").read_bytes()
for verb in (("push",), ("pull",), ("pull", "--replace")):
    code, _ = loop(b, "state", *verb)
    same = plan_path(b, "alpha").read_bytes() == mine and tip(bare) == remote_tip
    check(f"{' '.join(verb)} refused, both edits kept", code != 0 and same)

print("\n5. a remote with a loop config and no loop-state")
bare5, seed5 = remote_with_main("remote5")
loop(seed5, *INIT, "--no-git-hook")
git(seed5, "add", "-f", ".loop/config.toml")
git(seed5, "commit", "-qm", "add the loop config")
git(seed5, "push", "-q", "origin", "main")
c = clone_of(bare5, "C")
check("the clone has the config and no state ref", (c / ".loop/config.toml").is_file() and not tip(c))
code, said = loop(c, "state", "pull")
check("pull refused and names the missing ref", code != 0 and f"holds no {REF}" in said)
check("pull started no state", not tip(c))

shutil.rmtree(ROOT)
print(f"\n{len(failed)} failed: {failed}")
raise SystemExit(1 if failed else 0)
