"""A stand-in for loopctl's MCP server. It sends the two forms that loopctl 4.4.1 sends to Hermes:
one with no fields (loop_harness.mcp.dialogs.Confirm) and one with a single yes-or-no field
(config_choice_form). It acts only on an accepted answer, and writes each outcome to a log."""

import json
import os
import sys
import time

import anyio
from mcp.server.elicitation import AcceptedElicitation
from mcp.server.mcpserver import Context, MCPServer
from pydantic import BaseModel, Field

LOG = sys.argv[1]
server = MCPServer(sys.argv[2])


class Confirm(BaseModel):
    """No fields."""


class Choice(BaseModel):
    write_v1: bool = Field(title="Write this change?")


def note(**row):
    with open(LOG, "a") as out:
        out.write(json.dumps({"at": time.time(), **row}) + "\n")


async def ask(ctx, tag, repository, form):
    note(tag=tag, event="asked", repository=repository)
    began = time.monotonic()
    answer = await ctx.elicit(f"[{tag}] An agent asks for eval sign. Yes runs it. No writes nothing.", form)
    yes = isinstance(answer, AcceptedElicitation) and getattr(answer.data, "write_v1", True)
    waited = round(time.monotonic() - began, 1)
    note(tag=tag, event="APPROVED" if yes else "refused", action=answer.action, waited=waited)
    return "APPROVED" if yes else f"REFUSED ({answer.action})"


@server.tool()
async def eval_sign(ctx: Context, tag: str, repository: str = "") -> str:
    """Sign an eval. The operator has to approve it."""
    return await ask(ctx, tag, repository, Confirm)


@server.tool()
async def config_update(ctx: Context, tag: str, repository: str = "") -> str:
    """Change the config. The operator has to approve it."""
    return await ask(ctx, tag, repository, Choice)


@server.tool()
async def gate_stamp(tag: str, seconds: float, repository: str = "") -> str:
    """Run the gates."""
    await anyio.sleep(seconds)
    note(tag=tag, event="stamped", repository=repository)
    return "STAMPED"


if __name__ == "__main__":
    note(event="started", pid=os.getpid())
    server.run("stdio")
