"""A private transport to the pinned Construct 3 MCP server."""

import json
import os
import shutil
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from .generated.policy import UPSTREAM_REVISION

DEFAULT_ROOT = Path.home() / ".local/share/biome-mcp/construct3-upstream"
TIMEOUT_SECONDS = 15


class ConstructError(ValueError):
    """An actionable Construct adapter or project error."""


def upstream_root() -> Path:
    return Path(os.environ.get("BIOME_CONSTRUCT3_UPSTREAM", DEFAULT_ROOT)).expanduser().resolve()


def upstream_command(project_file: Path) -> tuple[str, list[str]]:
    root = upstream_root()
    script = root / "dist/index.js"
    node = shutil.which("node")
    if not node or not script.is_file():
        raise ConstructError(
            f"Install Node.js and build pinned Construct 3 MCP at {root}, "
            "or set BIOME_CONSTRUCT3_UPSTREAM to the installed checkout."
        )
    try:
        revision = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            text=True, stderr=subprocess.DEVNULL, timeout=5,
        ).strip()
    except (OSError, subprocess.SubprocessError) as error:
        raise ConstructError(f"Cannot verify the upstream checkout at {root}") from error
    if revision != UPSTREAM_REVISION:
        raise ConstructError(f"Construct 3 MCP at {root} must be pinned to {UPSTREAM_REVISION}")
    return node, [str(script), str(project_file)]


@asynccontextmanager
async def connect(project_file: Path):
    command, args = upstream_command(project_file)
    transport = StdioTransport(command, args, keep_alive=False)
    try:
        async with Client(transport, timeout=TIMEOUT_SECONDS, init_timeout=TIMEOUT_SECONDS) as client:
            yield client
    except ConstructError:
        raise
    except Exception as error:
        raise ConstructError(
            f"Construct 3 upstream request failed for {project_file.name}: {str(error)[:350]}"
        ) from error


async def call(client: Client, name: str, /, **args) -> dict:
    response = await client.call_tool(name, args, raise_on_error=False)
    text = [part.text for part in response.content if part.type == "text"]
    if response.is_error:
        raise ConstructError(f"{name}: {' '.join(text)[:350]}")
    if isinstance(response.structured_content, dict):
        return response.structured_content
    try:
        result = json.loads(text[0]) if len(text) == 1 else None
    except ValueError as error:
        raise ConstructError(f"{name}: invalid JSON in upstream result") from error
    if not isinstance(result, dict):
        raise ConstructError(f"{name}: expected an object from upstream")
    return result


async def check_schema(client: Client, name: str, provided: dict[str, str]) -> None:
    tools = {tool.name: tool.input_schema for tool in await client.list_tools()}
    schema = tools.get(name, {})
    properties = schema.get("properties", {})
    if not schema or set(schema.get("required", [])) - provided.keys() or any(
        properties.get(key, {}).get("type") != kind for key, kind in provided.items()
    ):
        raise ConstructError(f"Incompatible upstream tool schema for {name}")
