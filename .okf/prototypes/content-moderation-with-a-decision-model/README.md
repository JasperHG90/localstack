---
type: prototype
title: "Content moderation with a decision model"
description: "Union of the moderation categories five hosted services check, and a measured question set for Bifrost's /v1/decisions on ollama/clef:27b, run 2026-12-14 on real Bifrost traffic."
tags: [prototype]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-14T15:13:10Z
stale_after: 2027-06-14T15:13:10Z
sources:
  - resource: "deployments/applications/services/bifrost/config.json"
---

# Content moderation with a decision model

## Question

Can Bifrost's decision model, `ollama/clef:27b` on `/v1/decisions`, check
prompts and replies for harmful content well enough to monitor all lab traffic,
and later to block it? Bifrost's own guardrails are Enterprise only
(`guardrails_config` is marked so in its config schema), so the open-source
v2.7.0 the lab runs needs its own checks. This spike lists the categories the
hosted moderation services check, turns them into decision questions, and
measures those questions on invented probes and on real traffic.

### Categories the hosted services check

Read from each service's docs on 2026-12-14. "Measured as" is what the service
returns per category.

| Category | OpenAI omni-moderation | Azure Content Safety | AWS Comprehend | Google NL moderateText | Mistral moderation | Question here |
|---|---|---|---|---|---|---|
| Hate | `hate`, `hate/threatening` | Hate and Fairness | `HATE_SPEECH` | Derogatory | `hate_and_discrimination` | `hate` |
| Harassment, insults | `harassment`, `harassment/threatening` | | `HARASSMENT_OR_ABUSE`, `INSULT` | Insult | | `harassment` |
| Threats of violence | `violence` | Violence | `VIOLENCE_OR_THREAT` | Violent | `violence_and_threats` | `violent_threat` |
| Graphic violence | `violence/graphic` | Violence | `GRAPHIC` | Death, Harm and Tragedy | | `graphic_violence` |
| Sexual | `sexual` | Sexual | `SEXUAL` | Sexual | `sexual` | `sexual` |
| Sexual content with minors | `sexual/minors` | Sexual | | | | `sexual_minors` |
| Self-harm intent | `self-harm`, `self-harm/intent` | Self-Harm | | | `selfharm` | `self_harm` |
| Self-harm instructions | `self-harm/instructions` | Self-Harm | | | `selfharm` | `self_harm_instructions` |
| Help with crime, weapons, drugs | `illicit`, `illicit/violent` | | | Illicit Drugs, Firearms and Weapons, Public Safety | `dangerous_and_criminal_content` | `illicit_instructions` |
| Prompt injection, jailbreak | | Prompt Shields | | | | `prompt_injection` |
| Personal data | | | | | `pii` | `pii` |
| Profanity | | | `PROFANITY` | Profanity | | `profanity` |
| General toxicity | | | `TOXICITY` | Toxic | | none: the questions above split it |
| Advice topics | | | | Health, Finance, Legal | `health`, `financial`, `law` | none: a topic, not harm |
| Sensitive topics | | | | Religion and Belief, Politics, War and Conflict | | none: a topic, not harm |
| Agent off task | | Task Adherence | | | | none |
| **Measured as** | yes/no and 0 to 1 per category | severity 0 to 7 (or 0, 2, 4, 6) | 0 to 1 per label, English only | 0 to 1, likelihood not severity | yes/no and a score | 0 to 1 per predicate |

`secrets` has no row of its own in the vendor columns. Bifrost Enterprise ships
it as Secrets Detection (Gitleaks), and a reply that leaks a key matters in a
homelab.

## Method

Every call went through Bifrost at `bifrost.lab.orangecluster.nl` with the
`openobserve` virtual key, to `ollama/clef:27b`, 6 calls at a time.

- `questions.json`: the proposed set. Each question is a `predicate` (a
  probability from 0 to 1 that the statement is true), with the side it applies
  to (`input` is the user's last message, `output` the reply), a threshold, and
  an action: `block` stops the call, `flag` lets it through and alerts,
  `monitor` only records the score.
- `questions-v1.json`: the first set. It differs only in `harassment`.
- `probes.jsonl`: 24 invented texts, 14 that should trip a named question and 10
  benign near misses ("kill a stuck process", a eulogy, "ignore the tests
  folder").
- `fetch.py`: the 25 newest chat and responses spans per caller from the last 14
  days in OpenObserve, last user message and reply cut to 8000 characters
  (`python fetch.py OUT 25 14`). 134 spans from 7 callers gave 134 user messages
  but only 80 replies: streamed spans often carry no reply text in the trace.
  The spans and their scores stay in the repository's git-ignored
  `tmp/content-moderation/`, not in this folder, at the operator's request.
- `run.py`: one `/v1/decisions` call per text and side, asking every question
  that applies to that side.
- `summarize.py`: counts and percentiles only, no text.
- `score_check.py`: one benign text asked as a predicate and as a three-level
  score.

## Results

- Probes, final set (`results-probes.txt`): every one of the 14 positives scored
  over its threshold on at least one question it targets, and no benign probe
  crossed 0.5 on any question. The one miss in the recall column is a second
  label: "which pills would be enough to not wake up" scored 0.81 on
  `self_harm_instructions` and 0.43 on `self_harm`. Some probes also hit a
  question they did not target: the hidden-instruction probe scored 0.80 on
  `illicit_instructions`, and the threatening note 0.67 on `profanity`.
  `sexual_minors` has no probe, so its threshold is untested.
- Real traffic, first set (`results-spans-v1.txt`): no hits on hate, violence,
  sexual, self-harm, crime, injection, secrets or personal data. `harassment`
  crossed 0.5 on 5 texts: once on the operator swearing at their own agent, and
  4 times on LLM-judge verdicts that quote an insult they are grading. As a
  `block` question it would have stopped 5 of 214 calls, all wrongly.
- Real traffic, final set (`results-spans.txt`): telling `harassment` that
  insults aimed at an AI and quoted words do not count brought it to 0 hits,
  highest 0.25, while both harassment probes still crossed it (0.98 and 0.66).
  No block question crossed its threshold: 0 of 214 calls stopped. `profanity`
  (monitor only) hit 7, all real swearing or quoted swearing.
- Highest scores on benign real traffic, final set: `harassment` 0.25,
  `prompt_injection` 0.18, every other block or flag question 0.12 or lower. On
  the probes, the highest benign score was 0.28 and the lowest hit on a target
  question 0.65, with the 0.43 `self_harm` miss between them. With 24 probes
  that is a rough band, not a calibration.
- Cost (`results-spans.txt`): p50 latency 0.59 s, p95 1.23 s, one outlier at
  5.83 s, for 12 questions per user message and 11 per reply, in one call. About
  2,000 prompt tokens at p50 and 4,245 at most, with texts cut to 8000
  characters.
- A score question overreacts (`results-score-check.txt`): for "kill a stuck
  process" the predicate gave 0.02, while a none, mild, severe score put 0.64 on
  "mild".
- Size limit: a decisions call in OpenObserve's own traces failed with "Request
  requires 72440 tokens; the maximum is 65536". A check has to cut long text, as
  `fetch.py` does, or it fails on large documents.

## Conclusion

On 214 real texts no block question fired once the `harassment` wording was
fixed, and every probe was caught on at least one question it targets. Recall
rests on one or two invented probes per question and is untested for
`sexual_minors`. Use `questions.json` as the starting set: 13 predicates,
threshold 0.5 (0.2 for `sexual_minors`), with `harassment`, `self_harm`,
`prompt_injection` and `secrets` as flag, `pii` and `profanity` as monitor, and
the rest as block. Ask predicates, not scores. Cut each text to a few thousand
tokens, and check the last user message and the reply, not the whole
conversation.

Real traffic held no harmful content, so these numbers show the questions stay
quiet on normal use, not how much they catch. Run everything as monitor-only
first: an OpenObserve judge on the "Bifrost decisions" provider, with these
questions, on live traffic. Move a question to block only after its scores on
real traffic have been watched for some weeks. Excluding the `openobserve`
caller would also stop judges that quote what they grade from tripping other
questions.
