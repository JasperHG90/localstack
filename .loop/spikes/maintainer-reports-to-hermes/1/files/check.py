import asyncio, hashlib, hmac, json, os, time, urllib.request, urllib.error
from unittest.mock import AsyncMock, MagicMock
from gateway.config import Platform, load_gateway_config
from gateway.platforms.base import SendResult
from gateway.platforms.webhook import WebhookAdapter
import gateway.mirror as mirror
cfg = load_gateway_config()
pc = cfg.platforms[Platform.WEBHOOK]
print("enabled", pc.enabled, "secret from env", pc.extra.get("secret") == os.environ["WEBHOOK_SECRET"], "routes", list(pc.extra.get("routes", {})))
print("telegram home", bool(cfg.get_home_channel(Platform.TELEGRAM)))
def post(text, secret, scheme="v2", age=0, rid="r1"):
    body = json.dumps({"text": text}).encode(); ts = str(int(time.time()) - age)
    sig = hmac.new(secret.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    h = {"Content-Type": "application/json", "X-Webhook-Timestamp": ts, "X-Request-ID": rid}
    if scheme: h["X-Webhook-Signature-V2"] = sig
    r = urllib.request.Request("http://127.0.0.1:8644/webhooks/cluster-maintainer", body, h)
    try:
        with urllib.request.urlopen(r, timeout=10) as a: return a.status, a.read().decode()[:120]
    except urllib.error.HTTPError as e: return e.code, e.read().decode()[:120]
async def main():
    a = WebhookAdapter(pc); a.handle_message = AsyncMock()
    tg = AsyncMock(); tg.send = AsyncMock(return_value=SendResult(success=True))
    run = MagicMock(); run.config = cfg; run._authorization_adapter = lambda p, profile=None: tg if p == Platform.TELEGRAM else None
    run._shared_bot_target_allowed = lambda *x: True
    a.gateway_runner = run
    seen = []; mirror.mirror_to_session = lambda *x, **k: seen.append((x, k)) or True
    print("up", await a.connect())
    s = os.environ["WEBHOOK_SECRET"]; t = asyncio.to_thread
    print("good", await t(post, "Maintainer check: 4 items {event_type} {__raw__}", s))
    print("again, same id", await t(post, "Maintainer check", s))
    print("wrong secret", await t(post, "x", "wrong", rid="r2")); print("no signature", await t(post, "x", s, None, rid="r3")); print("old", await t(post, "x", s, "v2", 900, "r4"))
    tg.send.return_value = SendResult(success=False, error="down"); print("telegram down", await t(post, "y", s, rid="r5"))
    print("sent to telegram", [c.args[1] for c in tg.send.call_args_list]); print("mirrored", [(x[0], x[2], k["role"]) for x, k in seen]); print("model runs", a.handle_message.call_count)
    await a.disconnect()
asyncio.run(main())
