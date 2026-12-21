---
type: verdict
title: 'Verdict: bifrost-guard-plugin plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of bifrost-guard-plugin: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-17T18:56:29+00:00'
slug: bifrost-guard-plugin
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The approach holds and all three round 1 findings are resolved. One new finding blocks: the prescribed pattern set misses the Google key format issued since May 2026, and for AWS it hides the key id but not the secret. Both are small edits to the set or the known gaps.

## Checked

- Read spikes 5 and 6 (scripts, output, run.json), the earlier spikes, `gateway.yaml`, its tests, the component page, and the mask code in the v1.8.1 source.
- Reran spike 5's script on the real image with the same result: 1,152 texts, no leak, no broken JSON, no other change. Its assertion is sound: each text must equal the prefix, up to two digits, `<masked>` and the suffix, after the JSON is parsed.
- Looked for a match that starts or ends inside a JSON escape. Only a control or non-ASCII character whose escape ends in `b`, right before `sn` and nine digits, could do it. Not a practical risk.
- Sent 15 more invented values through the image, as a message and as tool arguments. Masked: the new stateless GitHub app token (through the JWT pattern, its app id stays), Anthropic OAuth, OpenAI service account, a short Ed25519 key, a key with CRLF line ends, two secrets in one text. Not masked: see p4 and the notes.
- Ran the new set over spike 2's sample: no match in 134 messages and 80 replies. The plan claims this, but no spike had recorded it. In tracked files it matched 7 times.
- No pattern holds `$`, `%{` or doubled braces, so Terraform, the Nomad template and the config loader leave them alone.
- Spike 6 uses the same `patterns.json` as spike 5. I did not query live traces.
- Problems, goals and outcomes match the prose, apart from what p4 says about O1. O2 does need O1.

Containers and the network were removed.

## Findings

**p1: resolved.** The leading `\b` is gone, and every format is masked after all twelve separators.

**p2: resolved.** The recount covers Hermes's whole prompts too, and the plan gives the matches it found.

**p3: resolved.** G1 and the known gaps now match what the gateway visits.

**p4: the set misses current Google keys and the AWS secret.** Google's Gemini API key page says: "Starting May 28, 2026, all new API keys created in Google AI Studio are automatically created as auth keys." Posts on Google's developer forum describe these as starting with `AQ.` and 53 characters long. An invented one reached the provider unmasked in a message and in tool arguments. This cluster uses Gemini, so this is the Google key most likely to turn up. Spike 5 says its key shapes come from general knowledge and no real key was tried, and the plan does not carry that limit over.

A fix that worked here: `(?:AIza[A-Za-z0-9_-]{35}|AQ\.[A-Za-z0-9_-]{40,})`. With it, spike 5's script plus an `AQ.` value gave 1,224 texts with no leak, no broken JSON and no other change. It matched nothing in the sample or in tracked files. The plan should name this expression, or a new spike's file, since it now says to use spike 5's file as it is.

For AWS, the 40-character secret access key has no prefix, so only a labeled pattern could catch it. Either add one, such as after `aws_secret_access_key`, or list it as a known gap. Otherwise the docs will suggest that AWS credentials are covered.

## Notes

Not findings, but worth a line in the known gaps:

- `bsn_number=123456782` passes, because an underscore after the label is not a word boundary. A BSN written with dots passes too, as does a lowercase IBAN.
- Slack app-level tokens (`xapp-`) pass.
- A recount over live traces is not needed for the `AQ.` form.
- No split is needed.
