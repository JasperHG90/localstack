"""Bifrost gateway provider profile.

Points hermes at the self-hosted Bifrost LLM gateway running on this node.
Each chat call carries the hermes session id as a Bifrost dimension header,
so Bifrost's traces group a conversation under gen_ai.conversation.id.
"""

from typing import Any

from providers import register_provider
from providers.base import ProviderProfile


class BifrostProfile(ProviderProfile):
    def build_api_kwargs_extras(
        self, *, reasoning_config: dict | None = None, **context: Any
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        session_id = context.get("session_id")
        if not session_id:
            return {}, {}
        return {}, {"extra_headers": {"x-bf-dim-gen_ai.conversation.id": session_id}}


bifrost = BifrostProfile(
    name="bifrost",
    aliases=("bifrost-gateway",),
    display_name="Bifrost Gateway",
    description="Self-hosted Bifrost LLM gateway (Ollama Cloud + Gemini)",
    env_vars=("BIFROST_API_KEY",),
    base_url="http://127.0.0.1:8080/v1",
    default_aux_model="ollama/deepseek-v4.1-flash",
)

register_provider(bifrost)
