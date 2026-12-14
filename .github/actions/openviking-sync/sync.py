"""Mirror git-tracked folders into one prefix of an S3 bucket, using a manifest.

The manifest, `<prefix>/_state/manifest.json`, maps each synced repo-relative
path to its sha256. A run uploads files whose hash differs from it and deletes
keys it lists whose file is gone, so the credential never needs to list the
bucket. After any change it writes the manifest as the bucket now stands: a
failed upload keeps its old entry and a failed delete keeps its entry, so the
next run retries exactly those. Uploads go up in batches of CHECKPOINT
files, one `aws s3 cp --recursive` process each, and the manifest is written
after every batch, so a run killed partway keeps its progress. A failed
checkpoint write is reported but does not fail the run. Any other failure
exits non-zero.

With --push-manifest, a run that uploaded or deleted any `.okf/` Markdown file
other than a generated `index.md` then writes `<prefix>/_state/pushes/<sha>.json`:
the commit subject and, per file, its whole text when added, a unified diff
against the bucket's old copy when changed, or only its path when deleted.
ov-sync-consumer turns it into OpenViking memory sessions. The diff is taken
against the bucket, not git, so it holds for a push of several commits and a
shallow checkout.

Standard library only; S3 calls go through the `aws` CLI on the runner.
"""

import argparse
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MANIFEST = "_state/manifest.json"
PUSHES = "_state/pushes/"
# Starting the aws CLI costs seconds of CPU on a runner, which made one
# process per file too slow for a first sync of hundreds of files.
CHECKPOINT = 100
DELETE_WORKERS = 8
# A single PUT per file, as put-object did: no multipart upload, whose extra
# calls the CI credential's policy does not name. Parallel inside one process.
AWS_CONFIG = """[default]
s3 =
  multipart_threshold = 5GB
  max_concurrent_requests = 32
"""


class S3:
    def __init__(self, endpoint: str, bucket: str) -> None:
        self.endpoint = endpoint
        self.bucket = bucket

    def call(self, op: str, key: str, *extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                "aws",
                "--endpoint-url",
                self.endpoint,
                "s3api",
                op,
                "--bucket",
                self.bucket,
            ]
            + ["--key", key, *extra],
            capture_output=True,
            text=True,
            check=False,
        )


def tracked_hashes(folders: list[str]) -> dict[str, str]:
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", *folders],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    hashes = {}
    for path in filter(None, listed.split("\0")):
        file = Path(path)
        # A submodule is listed as a directory; a file deleted but not yet
        # committed is listed and absent. Neither has content to sync.
        if file.is_file():
            hashes[path] = hashlib.sha256(file.read_bytes()).hexdigest()
    return hashes


def read_manifest(s3: S3, key: str, scratch: Path) -> dict[str, str]:
    out = scratch / "manifest.json"
    result = s3.call("get-object", key, str(out))
    if result.returncode == 0:
        manifest: dict[str, str] = json.loads(out.read_text())
        return manifest
    if "NoSuchKey" in result.stderr:
        return {}
    sys.exit(f"reading {key} failed: {result.stderr.strip()}")


def upload_batch(s3: S3, prefix: str, paths: list[str], scratch: Path) -> set[str]:
    """Upload `paths` in one aws process; return the paths it reports as uploaded."""
    stage = scratch / "stage"
    shutil.rmtree(stage, ignore_errors=True)
    for path in paths:
        target = stage / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    config = scratch / "aws-config"
    config.write_text(AWS_CONFIG)
    destination = f"s3://{s3.bucket}/{prefix}"
    result = subprocess.run(
        ["aws", "--endpoint-url", s3.endpoint, "s3", "cp", str(stage), destination]
        + ["--recursive", "--no-progress"],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "AWS_CONFIG_FILE": str(config)},
    )
    for line in filter(None, (line.strip() for line in result.stderr.splitlines())):
        print(f"::error::{line}")
    marker = f" to {destination}"
    return {
        line.rpartition(marker)[2]
        for line in result.stdout.splitlines()
        if line.startswith("upload: ") and marker in line
    }


def write_manifest(s3: S3, key: str, state: dict[str, str], scratch: Path) -> bool:
    body = scratch / "new-manifest.json"
    body.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
    result = s3.call("put-object", key, "--body", str(body))
    if result.returncode != 0:
        print(f"::error::writing the manifest failed: {result.stderr.strip()}")
    return result.returncode == 0


def is_knowledge(path: str) -> bool:
    return (
        path.startswith(".okf/")
        and path.endswith(".md")
        and Path(path).name != "index.md"
    )


def read_old_text(s3: S3, key: str, scratch: Path) -> str | None:
    """The bucket's copy of key, or None when it is missing or unreadable."""
    out = scratch / "old-object"
    result = s3.call("get-object", key, str(out))
    if result.returncode != 0:
        return None
    return out.read_text(errors="replace")


def push_entry(path: str, old_text: str | None) -> dict[str, str]:
    text = Path(path).read_text(errors="replace")
    if old_text is None:
        return {"path": path, "change": "added", "text": text}
    diff = difflib.unified_diff(
        old_text.splitlines(keepends=True),
        text.splitlines(keepends=True),
        fromfile=f"a/{path}",
        tofile=f"b/{path}",
    )
    return {"path": path, "change": "changed", "diff": "".join(diff)}


def write_push_manifest(
    s3: S3, prefix: str, sha: str, files: list[dict[str, str]], scratch: Path
) -> bool:
    subject = subprocess.run(
        ["git", "log", "-1", "--format=%s"], capture_output=True, text=True, check=False
    ).stdout.strip()
    body = scratch / "push.json"
    data = {"repo": prefix.rstrip("/"), "sha": sha, "subject": subject, "files": files}
    body.write_text(json.dumps(data, indent=1) + "\n")
    result = s3.call("put-object", f"{prefix}{PUSHES}{sha}.json", "--body", str(body))
    if result.returncode != 0:
        print(f"::error::writing the push manifest failed: {result.stderr.strip()}")
    return result.returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--prefix", required=True, help="<owner>/<repo>")
    parser.add_argument("--endpoint", required=True)
    parser.add_argument(
        "--folders", required=True, help="whitespace-separated, repo-relative"
    )
    parser.add_argument("--push-manifest", action="store_true")
    parser.add_argument(
        "--sha", default="", help="the pushed commit, with --push-manifest"
    )
    args = parser.parse_args()
    if args.push_manifest and not args.sha:
        parser.error("--push-manifest needs --sha")

    prefix = args.prefix.strip("/") + "/"
    s3 = S3(args.endpoint, args.bucket)
    with tempfile.TemporaryDirectory() as tmp:
        old = read_manifest(s3, prefix + MANIFEST, Path(tmp))
        new = tracked_hashes(args.folders.split())
        uploads = sorted(p for p, digest in new.items() if old.get(p) != digest)
        deletes = sorted(p for p in old if p not in new)
        old_texts: dict[str, str | None] = {}
        if args.push_manifest:
            for path in filter(is_knowledge, uploads):
                old_texts[path] = (
                    read_old_text(s3, prefix + path, Path(tmp)) if path in old else None
                )
        pushed: list[dict[str, str]] = []

        def delete(path: str) -> tuple[str, subprocess.CompletedProcess[str]]:
            return path, s3.call("delete-object", prefix + path)

        state = dict(old)
        failed = 0
        for start in range(0, len(uploads), CHECKPOINT):
            batch = uploads[start : start + CHECKPOINT]
            uploaded = upload_batch(s3, prefix, batch, Path(tmp))
            for path in batch:
                if path in uploaded:
                    state[path] = new[path]
                    print(f"uploaded {prefix}{path}")
                    if path in old_texts:
                        pushed.append(push_entry(path, old_texts[path]))
                else:
                    failed += 1
                    print(f"::error::upload of {path} failed")
            if start + CHECKPOINT < len(uploads):
                write_manifest(s3, prefix + MANIFEST, state, Path(tmp))
        with ThreadPoolExecutor(DELETE_WORKERS) as pool:
            for path, result in pool.map(delete, deletes):
                if result.returncode == 0:
                    del state[path]
                    print(f"deleted {prefix}{path}")
                    if args.push_manifest and is_knowledge(path):
                        pushed.append({"path": path, "change": "deleted"})
                else:
                    failed += 1
                    print(f"::error::delete of {path} failed: {result.stderr.strip()}")

        print(f"{len(uploads)} to upload, {len(deletes)} to delete, {failed} failed")
        if pushed and not write_push_manifest(s3, prefix, args.sha, pushed, Path(tmp)):
            failed += 1
        if state != old and not write_manifest(s3, prefix + MANIFEST, state, Path(tmp)):
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
