#!/bin/sh
# Checks OpenObserve's /healthz and posts to Telegram when the result differs
# from the last run's: one message when it goes down, one when it comes back.
# Run by the periodic openobserve-watcher job every five minutes.
#
# STATE_FILE holds `up` or `down` between runs. A missing file reads as up.
# The new state is written only after Telegram accepts the message, so a
# failed send is retried on the next run instead of lost.
#
# TELEGRAM_CONFIG is a curl config file holding the sendMessage URL, bot
# token included, so the token never reaches a command line where `ps` shows
# it. Never add `set -x`.
#
# This file is injected into a Nomad jobspec heredoc. A dollar sign followed
# by a brace, a percent sign followed by a brace, and a doubled brace must not
# appear anywhere in it, comments included. Plain $name expansion is fine.

set -u

: "$HEALTHZ_URL" "$STATE_FILE" "$TELEGRAM_CONFIG" "$TELEGRAM_CHAT_ID"

previous=up
[ "$(cat "$STATE_FILE" 2>/dev/null)" = down ] && previous=down

# --retry-connrefused: a stopped OpenObserve refuses the connection, which
# curl does not retry by default.
if curl -sf -o /dev/null --max-time 10 --retry 2 --retry-delay 1 \
  --retry-connrefused "$HEALTHZ_URL"; then
  current=up
else
  current=down
fi

if [ "$current" = "$previous" ]; then
  echo "OpenObserve is still $current"
  exit 0
fi

if [ "$current" = down ]; then
  text="[watcher] OpenObserve is down"
else
  text="[watcher] OpenObserve is back"
fi

if ! curl -sf -o /dev/null --max-time 10 -K "$TELEGRAM_CONFIG" \
  --data-urlencode "chat_id=$TELEGRAM_CHAT_ID" --data-urlencode "text=$text"; then
  echo "OpenObserve is $current, but Telegram refused the message; the next run tries again" >&2
  exit 1
fi

if ! echo "$current" >"$STATE_FILE"; then
  echo "sent: $text, but could not write $STATE_FILE; the next run sends it again" >&2
  exit 1
fi
echo "OpenObserve is $current; sent: $text"
