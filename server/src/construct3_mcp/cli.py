"""Serve MCP or use the same validated tools from the shared CLI."""

from biome_mcp.cli.engine import engine_cli

from .bridge import ConstructBridge
from .generated.tools import TOOL_SPECS
from .server import create_server
from .skills import BATCH_SKILL


def main() -> int:
    return engine_cli(create_server, ConstructBridge, TOOL_SPECS, batch_skill=BATCH_SKILL)
