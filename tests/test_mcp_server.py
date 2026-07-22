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
        async def scenario(runtime_dir: str) -> tuple[list[str], str, str]:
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
                review = await session.call_tool(
                    "review_sdlc_change",
                    {
                        "patch": (
                            "diff --git a/src/auth.py b/src/auth.py\n"
                            "--- a/src/auth.py\n"
                            "+++ b/src/auth.py\n"
                            "@@ -1 +1 @@\n"
                            "-old\n"
                            "+new"
                        ),
                        "context_files": {"src/auth.py": "def authorize(user): return user.is_admin"},
                        "available_tests": ["tests/test_auth.py"],
                    },
                )
            names = [tool.name for tool in tools.tools]
            text = "\n".join(getattr(content, "text", "") for content in response.content)
            review_text = "\n".join(getattr(content, "text", "") for content in review.content)
            return names, text, review_text

        with tempfile.TemporaryDirectory() as directory:
            tool_names, response_text, review_text = asyncio.run(scenario(directory))
        self.assertEqual(
            set(tool_names),
            {
                "run_agent_workflow",
                "run_bounded_python",
                "get_session_context",
                "list_runtime_skills",
                "review_sdlc_change",
            },
        )
        self.assertIn('"value": 42', response_text)
        self.assertIn('"tests/test_auth.py"', review_text)
        self.assertIn('"human_review_required": true', review_text)


if __name__ == "__main__":
    unittest.main()
