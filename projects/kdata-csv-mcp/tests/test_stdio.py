import asyncio
import json
import shutil
import sysconfig
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_installed_csv_stdio_server():
    executable = shutil.which("kdata-csv-mcp", path=sysconfig.get_path("scripts"))
    assert executable, "Install kdata-csv-mcp to test its console entry point"
    sample = Path(__file__).resolve().parents[1] / "examples" / "library.csv"
    args = {"file_path": str(sample)}

    async def round_trip():
        async with stdio_client(StdioServerParameters(command=executable)) as streams:
            async with ClientSession(*streams) as client:
                await client.initialize()
                listing = await client.list_tools()
                assert {tool.name for tool in listing.tools} == {
                    "inspect_csv", "preview_csv", "search_csv",
                }
                invalid = await client.call_tool("preview_csv", {**args, "offset": -1})
                assert invalid.isError and invalid.content[0].text
                info = await client.call_tool("inspect_csv", args)
                assert not info.isError and info.structuredContent["row_count"] == 3
                preview = await client.call_tool("preview_csv", {**args, "format": "json", "limit": 1})
                assert not preview.isError
                assert json.loads(preview.content[0].text)["rows"][0][0] == "0017"
                result = await client.call_tool("search_csv", {**args, "query": "솔빛분관"})
                assert not result.isError
                assert result.structuredContent["matches"][0]["row_number"] == 2

    asyncio.run(asyncio.wait_for(round_trip(), timeout=30))
