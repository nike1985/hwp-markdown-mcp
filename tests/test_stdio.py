import asyncio
import json
import shutil
import sysconfig
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_installed_stdio_server(sample_hwpx: Path) -> None:
    executable = shutil.which("hwp-markdown-mcp", path=sysconfig.get_path("scripts"))
    assert executable, "Install the project to test its console entry point"

    async def round_trip() -> None:
        args = {"file_path": str(sample_hwpx)}
        async with stdio_client(StdioServerParameters(command=executable)) as streams:
            async with ClientSession(*streams) as client:
                handshake = await client.initialize()
                assert handshake.serverInfo.name == "hwp-markdown-mcp"
                tools = await client.list_tools()
                assert {tool.name for tool in tools.tools} == {
                    "convert_hwp_to_markdown", "extract_hwp_tables", "get_hwp_info"
                }
                invalid = await client.call_tool("extract_hwp_tables", {**args, "format": "csv"})
                assert invalid.isError and "markdown" in invalid.content[0].text
                body = await client.call_tool("convert_hwp_to_markdown", args)
                assert not body.isError and "# 분기 보고서" in body.content[0].text
                tables = await client.call_tool("extract_hwp_tables", {**args, "format": "json"})
                assert not tables.isError
                assert json.loads(tables.content[0].text)[0][0] == ["항목", "금액", "비고"]
                info = await client.call_tool("get_hwp_info", args)
                assert not info.isError and info.structuredContent["table_count"] == 1

    asyncio.run(asyncio.wait_for(round_trip(), timeout=30))
