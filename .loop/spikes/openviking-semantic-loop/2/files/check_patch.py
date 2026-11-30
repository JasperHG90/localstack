"""Runs inside the patched image. Exits 0 when both sidecar lock sites wait
SIDECAR_LOCK_TIMEOUT_SECS and the semantic modules still import."""

import asyncio
import sys

import openviking.storage.abstract_overview as ao
import openviking.storage.queuefs.semantic_executor  # noqa: F401
import openviking.storage.queuefs.semantic_processor  # noqa: F401
from openviking.storage.errors import LockAcquisitionError

print("SIDECAR_LOCK_TIMEOUT_SECS =", ao.SIDECAR_LOCK_TIMEOUT_SECS)
seen = []


class Agfs:
    async def pathlock_acquire_exact_batch(self, paths, timeout_secs=0.0, *a, **k):
        seen.append(timeout_secs)
        raise LockAcquisitionError("busy (fake)")


class Fs:
    _async_agfs = Agfs()

    def _uri_to_path(self, uri, ctx=None):
        return "/local/" + uri.split("://", 1)[1]


async def fake_read(viking_fs, uri, ctx):
    return object()  # a sidecar exists, so the snapshot takes the lock


ao._read_existing_document = fake_read


async def main():
    for name, call in (
        (
            "write_abstract_overview (abstract_overview.py:581)",
            lambda: ao.write_abstract_overview(
                viking_fs=Fs(), dir_uri="viking://resources/x", overview="o", abstract="a", ctx=None
            ),
        ),
        (
            "read_abstract_overview_pending_snapshot (abstract_overview.py:852)",
            lambda: ao.read_abstract_overview_pending_snapshot(
                viking_fs=Fs(), dir_uri="viking://resources/x", ctx=None
            ),
        ),
    ):
        try:
            await call()
        except LockAcquisitionError:
            pass
        print(name, "-> timeout_secs", seen[-1] if seen else None)


asyncio.run(main())
ok = seen == [30.0, 30.0]
print("both sites wait 30 s:", ok)
sys.exit(0 if ok else 1)
