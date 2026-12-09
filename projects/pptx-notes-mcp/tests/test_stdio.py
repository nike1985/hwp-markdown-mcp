import asyncio
import json
import shutil
import sysconfig
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_installed_notes_stdio_server():
    executable = shutil.which("pptx-notes-mcp", path=sysconfig.get_path("scripts"))
    assert executable, "Install pptx-notes-mcp to test the console entry point"
    sample = Path(__file__).resolve().parents[1] / "examples" / "briefing.pptx"
    args = {"file_path": str(sample)}

    async def round_trip():
        async with stdio_client(StdioServerParameters(command=executable)) as streams:
            async with ClientSession(*streams) as client:
                await client.initialize()
                listing = await client.list_tools()
                assert {tool.name for tool in listing.tools} == {
                    "inspect_presentation", "read_slide_notes", "search_slide_notes",
                }
                invalid = await client.call_tool("read_slide_notes", {**args, "start_slide": 0})
                assert invalid.isError and invalid.content[0].text
                info = await client.call_tool("inspect_presentation", args)
                assert not info.isError and info.structuredContent["slide_count"] == 3
                page = await client.call_tool("read_slide_notes", {**args, "format": "json", "limit": 1})
                assert not page.isError
                assert json.loads(page.content[0].text)["slides"][0]["title"] == "첫 모임"
                result = await client.call_tool(
                    "search_slide_notes", {**args, "query": "질문", "include_hidden": False},
                )
                assert not result.isError
                assert [match["slide_number"] for match in result.structuredContent["matches"]] == [1]
                assert result.structuredContent["truncated"] is False

    asyncio.run(asyncio.wait_for(round_trip(), timeout=30))
