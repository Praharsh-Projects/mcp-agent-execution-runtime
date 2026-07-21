from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class McpServerTest(unittest.TestCase):
    def test_server_lists_tools_and_runs_workflow(self) -> None:
        async def scenario(runtime_dir: str) -> tuple[list[str], str]:
            parameters = StdioServerParameters(
                command=sys.executable,
                args=["-m", "mcp_agent_execution_runtime.mcp_server"],
                env={**os.environ, "MCP_AGENT_RUNTIME_HOME": runtime_dir, "PYTHONUNBUFFERED": "1"},
            )
            async with (
                stdio_client(parameters) as (read_stream, write_stream),
                ClientSession(read_stream, write_stream) as session,
            ):
                await session.initialize()
                tools = await session.list_tools()
                response = await session.call_tool(
                    "run_agent_workflow",
                    {"request": "calculate: 20 + 22", "session_id": "mcp-test"},
                )
            names = [tool.name for tool in tools.tools]
            text = "\n".join(getattr(content, "text", "") for content in response.content)
            return names, text

        with tempfile.TemporaryDirectory() as directory:
            tool_names, response_text = asyncio.run(scenario(directory))
        self.assertEqual(
            set(tool_names),
            {
                "run_agent_workflow",
                "run_bounded_python",
                "get_session_context",
                "list_runtime_skills",
            },
        )
        self.assertIn('"value": 42', response_text)


if __name__ == "__main__":
    unittest.main()
