# bifrost-agent

Points an AI agent in the job at the lab's Bifrost gateway with the caller's
own virtual key, read from Vault, and one session id per run. The agent's
model calls then show in OpenObserve under the caller's name. No key is
stored in GitHub.

```yaml
    steps:
      - uses: JasperHG90/localstack/.github/actions/lab-auth@<commit-sha>
        with:
          vault-role: my-repo-claude
      - uses: JasperHG90/localstack/.github/actions/bifrost-agent@<commit-sha>
        with:
          model: ollama/deepseek-v4.1-flash
      - uses: anthropics/claude-code-action@v1
        with:
          prompt: Summarize this repository in 5 bullets.
          classify_inline_comments: false
          claude_args: --model ollama/deepseek-v4.1-flash
```

The read works only for a caller with `bifrost_agent = true` in
`var.vault_ci_callers` and an entry of the same name in `ci_bifrost_agents`.
Inputs and what it exports:
[GitHub Actions reference](../../../docs/reference/github-actions.md#bifrost-agent).
Setting a workflow up:
[How to trace an AI agent in a GitHub workflow](../../../docs/how-to/trace-an-ai-agent-in-a-github-workflow.md).
