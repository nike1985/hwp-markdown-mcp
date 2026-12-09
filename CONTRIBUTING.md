# Contributing to hwp-markdown-mcp

## Getting started

Open the source checkout and use [uv](https://docs.astral.sh/uv/getting-started/installation/) to install the project and its development dependencies.

```sh
uv sync
uv run pytest
```

The package lives in `src/hwp_mcp/`. Run `uv run hwp-markdown-mcp` to launch the stdio server. To test the build, run `uv build`.

## Reporting a parsing issue

Include the file format, how the document was created, the tool call, and the expected and actual output. For a table, a small sketch of the original rows and columns can help reproduce a layout error. Share a minimal document you can redistribute and remove any personal information from its content and metadata.

## Submitting a change

Keep each pull request focused on one change. Include a regression test when fixing a parsing bug. Prefer a small fixture generated in `tests/` so reviewers can see which document structures exercise the code. Update both READMEs when the change affects installation, tool inputs or output. Run `uv run pytest` and describe the behavior you verified in the pull request.
