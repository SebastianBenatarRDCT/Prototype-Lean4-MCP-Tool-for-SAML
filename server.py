from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from engine import check_compliance as run_check

mcp = FastMCP(
    "Lean Compliance",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "127.0.0.1",
            "127.0.0.1:*",
            "localhost",
            "localhost:*",
            "*.ngrok-free.app",
            "*.ngrok-free.app:*",
        ],
        allowed_origins=[
            "http://127.0.0.1:8000",
            "http://localhost:8000",
            "https://chatgpt.com",
            "https://*.ngrok-free.app",
        ],
    ),
)

@mcp.tool()
def check_compliance(facts: dict[str, bool | None], rules: list[dict]) -> dict:
    """Check Boolean policy assertions with Lean. Missing evidence is unknown.

    Rules: {"id": "name", "assert": expression}. Expressions use fact, not,
    all, any, or implies. No arbitrary Lean code is accepted. A pass is only
    relative to supplied facts and rules, not a certification of a live system.
    """
    result = run_check(facts, rules)
    # A returned {"status": "error"} would otherwise be serialized as a
    # successful MCP tool result (isError: false).  Raise so FastMCP emits an
    # isError: true CallToolResult and clients can reliably withhold a verdict.
    if result.get("status") == "error":
        raise ToolError(result.get("error", "Lean compliance check failed"))
    return result

if __name__ == "__main__":
    mcp.run(transport="stdio")
