# Building the Claude Desktop extension

Run these commands from the repository root.

```sh
uv lock --check --project mcpb
uv run --frozen python tools/build_mcpb.py --output dist/hwp-markdown-mcp.mcpb
```

The script prints the SHA-256 of the archive. It packages the server sources, MIT license, manifest, and a separate uv project with a runtime-only lockfile. It uses fixed ZIP metadata and normalizes text to LF so different checkouts produce the same bytes.

For a release, keep the version in the root project, extension project, and manifest in sync. Update the root and extension lockfiles with `uv lock` and `uv lock --project mcpb` when their metadata changes.

Validate the manifest with the official CLI:

```sh
npx --yes --package @anthropic-ai/mcpb@2.1.2 -- mcpb validate mcpb/manifest.json
```

To exercise the same launch command as the extension host, unpack the archive into an empty directory and run `uv run --directory <unpacked-directory> --locked server/main.py`. Its stdio transport waits for an MCP client. First use downloads the pinned runtime dependencies into an isolated environment. [Official MCPB uv example](https://github.com/modelcontextprotocol/mcpb/tree/main/examples/hello-world-uv)
