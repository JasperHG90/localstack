# llm-guard

llm-guard is the webhook agentgateway calls before each chat call. It takes the
newest user message, asks one decision model every policy's question in a single
call, and answers pass or reject.

| File | Holds |
|---|---|
| `policy.go` | the policy file format and its checks |
| `judge.go` | the call to the decision model |
| `guard.go` | the webhook, which text is scored, and the verdict |
| `recent.go` | verdicts kept for the gateway's retries |
| `trace.go` | the span with the verdict and scores, put on the call's trace |

The policies are in `deployments/applications/services/llm-guard/policies/`, one
YAML file each. Changing one needs an apply and no new image.

```sh
just test      # gofmt, go vet and every test, in the golang image
just release   # build for arm64 and push the tag services.tf pins
```

Settings are environment variables, all required but the last: `LISTEN_ADDR`,
`POLICY_DIR`, `MODEL_URL`, `MODEL`, `TIMEOUT`, `TRACES_URL`, `SKIP_CALLERS`.

How it is deployed and what it misses:
[the component page](../../.okf/components/llm-guard.md).
