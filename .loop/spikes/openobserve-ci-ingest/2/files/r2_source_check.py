"""R2 source check: does claude-code-action@v1 hand job env to Claude Code, and
does Bifrost transports/v2.7.0 take a virtual key as a bearer token on
/anthropic/v1/messages? Clones both at their tags into a scratch dir and greps.
Exits 0 only when every load-bearing check holds."""

import json
import re
import subprocess
import sys
from pathlib import Path

WORK = Path("/tmp/claude-1000/s/982613833943/scratchpad/spike-r2/clones")
REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
CCA_URL, CCA_REF = "https://github.com/anthropics/claude-code-action", "v1"
BF_URL, BF_REF = "https://github.com/maximhq/bifrost", "transports/v2.7.0"

failures: list[str] = []


def clone(url: str, ref: str, name: str) -> Path:
    dest = WORK / name
    if dest.exists():
        subprocess.run(["rm", "-rf", str(dest)], check=True)
    WORK.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "clone", "-q", "-c", "advice.detachedHead=false", "--depth", "1",
         "--branch", ref, url, str(dest)],
        check=True,
    )
    sha = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"],
                         capture_output=True, text=True, check=True).stdout.strip()
    print(f"{name}: {url} @ {ref} = {sha}")
    return dest


def grep(root: Path, rel: str, pattern: str, ctx: int = 0) -> list[str]:
    lines = (root / rel).read_text().splitlines()
    hits = []
    for i, line in enumerate(lines):
        if re.search(pattern, line):
            for j in range(max(0, i - ctx), min(len(lines), i + ctx + 1)):
                hits.append(f"  {rel}:{j + 1}: {lines[j].strip()[:140]}")
    return hits


def check(label: str, root: Path, rel: str, pattern: str, ctx: int = 0,
          must: bool = True) -> list[str]:
    hits = grep(root, rel, pattern, ctx)
    status = "ok" if hits or not must else "MISSING"
    print(f"[{status}] {label}")
    print("\n".join(hits) if hits else "  (no match)")
    if must and not hits:
        failures.append(label)
    return hits


def check_absent(label: str, root: Path, globs: list[str], pattern: str) -> None:
    hits = []
    for g in globs:
        for f in root.glob(g):
            if "test" in f.name or "node_modules" in f.parts:
                continue
            for i, line in enumerate(f.read_text().splitlines()):
                if re.search(pattern, line):
                    hits.append(f"  {f.relative_to(root)}:{i + 1}: {line.strip()[:140]}")
    print(f"[{'ok' if not hits else 'FOUND'}] {label}")
    print("\n".join(hits) if hits else "  (none)")
    if hits:
        failures.append(label)


print("== (a) claude-code-action ==")
cca = clone(CCA_URL, CCA_REF, "claude-code-action")
check("anthropic_api_key input is optional", cca, "action.yml",
      r"^  anthropic_api_key:", ctx=2)
check("run step re-exports ANTHROPIC_BASE_URL / CUSTOM_HEADERS from env, API key from input||env",
      cca, "action.yml",
      r"ANTHROPIC_(BASE_URL|CUSTOM_HEADERS|API_KEY): \$\{\{")
check("action.yml comment on step env vs job env", cca, "action.yml",
      r"shadows the calling workflow")
print("[info] ANTHROPIC_AUTH_TOKEN named anywhere in action.yml or src: "
      + str(any("ANTHROPIC_AUTH_TOKEN" in p.read_text()
                for p in [cca / "action.yml", *cca.glob("src/**/*.ts"),
                          *cca.glob("base-action/src/**/*.ts")])))
check("Claude Code (SDK) env is a copy of process.env", cca,
      "base-action/src/parse-sdk-options.ts", r"\{ \.\.\.process\.env \}")
check("SDK env deletes only OIDC vars and ALL_INPUTS", cca,
      "base-action/src/parse-sdk-options.ts", r"delete env\.")
check_absent("no code sets/deletes ANTHROPIC_BASE_URL, AUTH_TOKEN or CUSTOM_HEADERS",
             cca, ["src/**/*.ts", "base-action/src/**/*.ts"],
             r"(process\.)?env\.ANTHROPIC_(BASE_URL|AUTH_TOKEN|CUSTOM_HEADERS)\s*=(?!=)"
             r"|delete (process\.)?env\.ANTHROPIC_(BASE_URL|AUTH_TOKEN|CUSTOM_HEADERS)")
check("validate-env refuses to run without ANTHROPIC_API_KEY / OAuth token / WIF (AUTH_TOKEN not counted)",
      cca, "base-action/src/validate-env.ts",
      r"anthropicApiKey && !claudeCodeOAuthToken|is required when using direct Anthropic API")
check("custom ANTHROPIC_BASE_URL turns off the auto permission-mode default",
      cca, "src/modes/permission-mode.ts", r"process\.env\.ANTHROPIC_BASE_URL")
check("inline-comment classifier sends the anthropic_api_key INPUT (not env) to api.anthropic.com",
      cca, "src/entrypoints/post-buffered-inline-comments.ts",
      r'getActionInput\("anthropic_api_key"\)|api\.anthropic\.com|"x-api-key"')
check("classify_inline_comments defaults to true", cca, "action.yml",
      r"^  classify_inline_comments:", ctx=3)
check("getActionInput reads ALL_INPUTS (inputs only)", cca,
      "src/entrypoints/collect-inputs.ts", r"ALL_INPUTS")

print("\n== (b) Bifrost transports/v2.7.0 ==")
bf = clone(BF_URL, BF_REF, "bifrost")
check("virtual key prefix", bf, "plugins/governance/main.go", r'VirtualKeyPrefix = ')
check("VK precedence doc", bf, "transports/bifrost-http/lib/virtualkey.go",
      r"^//  [1-6]\. ")
check("ConvertToBifrostContext: Bearer sk-bf-* becomes the virtual key", bf,
      "transports/bifrost-http/lib/ctx.go",
      r'keyStr == "authorization"|bifrostCtx\.SetValue\(schemas\.BifrostContextKeyVirtualKey, authHeaderValue\)')
check("auth middleware: Bearer sk-bf-* counts as a VK", bf,
      "transports/bifrost-http/handlers/middlewares.go",
      r'func virtualKeyFromHeaders|token != "" && strings\.HasPrefix\(strings\.ToLower\(token\), governance\.VirtualKeyPrefix\)')
check("InferenceMiddleware applies to every inference URL", bf,
      "transports/bifrost-http/handlers/middlewares.go",
      r"func \(m \*AuthMiddleware\) InferenceMiddleware", ctx=3)
check("/anthropic prefix + /v1/messages route", bf,
      "transports/bifrost-http/integrations/anthropic.go",
      r'CreateAnthropicRouteConfigs\("/anthropic"|^\s+"/v1/messages",')
check("integration routes build context via ConvertToBifrostContext", bf,
      "transports/bifrost-http/integrations/router.go",
      r"lib\.ConvertToBifrostContext\(ctx, g\.handlerStore\)")
check("anthropic API-key vs OAuth detection (x-api-key wins)", bf,
      "transports/bifrost-http/integrations/utils.go",
      r"func isAnthropicAPIKeyAuth|Peek\(\"x-api-key\"\)")

print("\n== lab config ==")
cfg = json.loads((REPO / "deployments/applications/services/bifrost/config.json").read_text())
enforce = cfg.get("client", {}).get("enforce_auth_on_inference")
auth_on = cfg.get("governance", {}).get("auth_config", {}).get("is_enabled")
print(f"  client.enforce_auth_on_inference = {enforce}")
print(f"  governance.auth_config.is_enabled = {auth_on}")
print(f"  virtual_keys in config.json: {len(cfg.get('governance', {}).get('virtual_keys', []))}")
if enforce is not True:
    failures.append("lab enforce_auth_on_inference not true")

print("\nFAILURES:", failures or "none")
sys.exit(1 if failures else 0)
