"""In Hermes 1.1.2, offline: does a repeat with the same webhook-id and a new timestamp arrive once?

Real: config loader, webhook adapter, replay receipts. Made up: the gateway runner, the Telegram connection.
"""
import asyncio, base64, hashlib, hmac, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from gateway.config import Platform, load_gateway_config
from gateway.platforms.base import SendResult
from gateway.platforms.webhook import WebhookAdapter

M, D = "cluster-maintainer", "cluster-diagnostician"
SECRETS = {M: os.environ["WEBHOOK_SECRET"], D: os.environ["DIAGNOSIS_WEBHOOK_SECRET"]}
failed = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, detail)
    if not ok:
        failed.append(what)


def post(route, text, rid, scheme, back, secret=None, sent_id=None):
    """back: how many seconds ago the request says it was signed."""
    body, now = json.dumps({"text": text}).encode(), str(int(time.time()) - back)
    key = (secret or SECRETS[route]).encode()
    h = {"Content-Type": "application/json", "webhook-id": sent_id or rid}
    if scheme == "v2":
        h |= {"X-Webhook-Timestamp": now, "X-Webhook-Signature-V2": hmac.new(key, f"{now}.".encode() + body, hashlib.sha256).hexdigest()}
    else:
        mac = hmac.new(key, f"{rid}.{now}.".encode() + body, hashlib.sha256).digest()
        h |= {"webhook-timestamp": now, "webhook-signature": "v1," + base64.b64encode(mac).decode()}
    try:
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:8644/webhooks/{route}", body, h), timeout=30) as a:
            return a.status, json.loads(a.read())["status"]
    except urllib.error.HTTPError as e:
        return e.code, ""


async def main():
    cfg = load_gateway_config()
    tg = MagicMock()
    tg.send = AsyncMock(return_value=SendResult(success=True))
    run = MagicMock()
    run.config = cfg
    run._authorization_adapter = lambda p, profile=None: tg if p == Platform.TELEGRAM else None
    run._shared_bot_target_allowed = lambda *x: True

    async def start():
        a = WebhookAdapter(cfg.platforms[Platform.WEBHOOK])
        a.gateway_runner = run
        check("the webhook starts", await a.connect())
        return a

    a, t = await start(), asyncio.to_thread
    n = lambda: tg.send.call_count
    for route in (M, D):
        for scheme, want in (("v2", 2), ("standard", 1)):
            before = n()
            got = [await t(post, route, f"text {scheme}", f"id-{route}-{scheme}", scheme, back) for back in (60, 0)]
            check(f"{route}: {scheme}, same id, two timestamps: sent {want}x", n() - before == want, got)
    before = n()
    got = await t(post, D, "text standard", "a new id", "standard", 0)
    check("a new id is sent again", n() - before == 1, got)

    await a.disconnect()
    a = await start()
    before = n()
    got = await t(post, D, "text standard", f"id-{D}-standard", "standard", 0)
    check("the id is still known after a restart", n() == before and got == (200, "duplicate"), got)

    before = n()
    for what, args in {
        "the other route's secret": dict(secret=SECRETS[M]),
        "another id than the signed one": dict(sent_id="other"),
    }.items():
        got = await t(lambda: post(D, "forged", "forged-" + what.replace(" ", "-").replace("'", ""), "standard", 0, **args))
        check(what + " is refused", got[0] in (401, 403, 404) and n() == before, got)
    got = await t(post, D, "old", "old", "standard", 301)
    check("a signature of 301 seconds ago is refused", got[0] in (401, 403, 404) and n() == before, got)

    tg.send.side_effect = None
    tg.send.return_value = SendResult(success=False, error="no")
    got = [await t(post, D, "refused", "refused", "standard", back) for back in (60, 0)]
    print("    Telegram refuses the text, same id twice:", got)
    await a.disconnect()


asyncio.run(main())
print("failed:", failed)
sys.exit(bool(failed))
