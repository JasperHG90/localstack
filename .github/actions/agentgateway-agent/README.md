# agentgateway-agent

Points an AI agent in the job at agentgateway, the lab's LLM gateway, with a
one-hour Vault token that names the caller, and one session id per run. The
agent's model calls then show in OpenObserve under the caller's name. GitHub
stores no key.

```yaml
    steps:
      - uses: JasperHG90/localstack/.github/actions/lab-auth@<commit-sha>
        with:
          vault-role: my-repo-claude
      - uses: JasperHG90/localstack/.github/actions/agentgateway-agent@<commit-sha>
        with:
          model: ollama/deepseek-v4.1-flash
      - uses: anthropics/claude-code-action@v1
        with:
          prompt: Summarize this repository in 5 bullets.
          classify_inline_comments: false
          claude_args: --model ollama/deepseek-v4.1-flash
```

It works only for a caller with `agentgateway = true` in
`var.vault_ci_callers` and an entry of the same name in `agentgateway_callers`.
Inputs and what it exports:
[GitHub Actions reference](../../../docs/reference/github-actions.md#agentgateway-agent).
Setting a workflow up:
[How to trace an AI agent in a GitHub workflow](../../../docs/how-to/trace-an-ai-agent-in-a-github-workflow.md).
