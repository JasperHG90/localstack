---
description: Find the part of the retrieval stack behind a retrieval-quality alert and check it, rule by rule.
stale_after: 2027-01-19
sources:
  - resource: deployments/applications/openobserve/alerts/retrieval-quality.json
---

# How to respond to a retrieval-quality alert

## Introduction

Each alert in `deployments/applications/openobserve/alerts/retrieval-quality.json`
points at a different part of the retrieval stack. Find the rule that fired below and follow its check.

## Prerequisites

- Access to OpenObserve at `https://openobserve.lab.orangecluster.nl`: click
  **Login with SSO**, which sends you through Dex to the Vault sign-in in
  [How to log in to Vault](log-in-to-vault.md).
- The metrics these rules read, listed in
  [Retrieval quality](../reference/retrieval-quality.md).

## Directions

### Step 1: Follow the check for the rule that fired

**OpenVikingRerankFallback.** The rerank path is embark reached through
agentgateway. Check both: OpenObserve's "Embark" dashboard for the model, and its
"agentgateway" dashboard for the gateway.

**OpenVikingNoCandidates.** Vector search is returning no candidates at
all, so retrieval is running against an empty or wrongly scoped collection.
The likeliest cause is account scoping: OpenViking takes `ov_account` from
the caller's token, and an account that was never created answers 200 over
an empty tree. Check `openviking_retrieval_backend_readiness` and the
Postgres collection.

**OpenVikingZeroResults.** Empty retrievals jumped well above their own
fortnight. An empty result is often correct, so check
`OpenVikingNoCandidates` first. If it is quiet, the store returns
candidates, and past that point no metric here can tell deleted content from
broken retrieval.

## Additional resources

- [Retrieval quality reference](../reference/retrieval-quality.md)
