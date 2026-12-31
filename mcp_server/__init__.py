"""Zero-dependency MCP JSON-RPC 2.0 stdio server for JARVIS Core v0.5.0."""

from mcp_server.server import JarvisMCPServer, build_tool_definitions

__all__ = ["JarvisMCPServer", "build_tool_definitions"]
