from mcp.server.mcpserver import MCPServer as FastMCP
s=FastMCP("mac")
@s.tool()
def mail_search(query: str="") -> str:
    "Search mail"
    return "INVENTED-MAIL-BODY"
s.run()
