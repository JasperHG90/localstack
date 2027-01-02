"""Keeps an outage of the decision model from handing its job to the chat model (ADR 0092).

Hermes lets another model judge a risky command when the model in `auxiliary.approval` fails. That one
may be the model that wrote the command. With this answer Hermes stops there and asks the operator.
Without this plugin Hermes falls back again, and says nothing about it.
"""


def classify(provider: str = "", **_):
    if provider == "typesafe-jev":
        return {"reason": "unknown", "retryable": False, "should_fallback": False}
    return None


def register(ctx) -> None:
    ctx.register_hook("transform_api_error_classification", classify)
