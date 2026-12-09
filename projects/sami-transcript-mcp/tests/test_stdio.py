import asyncio
import json
import shutil
import sysconfig
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_installed_stdio_server() -> None:
    executable = shutil.which("sami-transcript-mcp", path=sysconfig.get_path("scripts"))
    assert executable, "Install the project before testing its console entry point."
    path = str(Path(__file__).resolve().parents[1] / "examples" / "workshop.smi")

    async def round_trip() -> None:
        async with stdio_client(StdioServerParameters(command=executable)) as streams:
            async with ClientSession(*streams) as client:
                handshake = await client.initialize()
                assert handshake.serverInfo.name == "sami-transcript-mcp"
                tools = await client.list_tools()
                assert {tool.name for tool in tools.tools} == {
                    "inspect_subtitles", "read_transcript", "search_subtitles",
                }
                info = await client.call_tool("inspect_subtitles", {"file_path": path})
                assert not info.isError
                assert info.structuredContent["encoding"] == "cp949"
                assert info.structuredContent["cue_count"] == 6

                transcript = await client.call_tool("read_transcript", {
                    "file_path": path, "track": "KRCC", "start_ms": 2000,
                    "end_ms": 3000, "format": "json",
                })
                assert not transcript.isError
                assert json.loads(transcript.content[0].text)["cues"] == [
                    {"start_ms": 2000, "end_ms": 3000, "text": "마이크를 켜고\n녹음을 시작하세요."}
                ]
                matches = await client.call_tool("search_subtitles", {
                    "file_path": path, "track": "ENCC", "query": "save",
                })
                assert not matches.isError
                assert matches.structuredContent["matches"][0]["start_ms"] == 4500

                error = await client.call_tool("read_transcript", {"file_path": path, "track": "unknown"})
                assert error.isError and error.content[0].text.strip()

    asyncio.run(asyncio.wait_for(round_trip(), timeout=30))
