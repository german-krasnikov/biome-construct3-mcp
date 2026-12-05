"""Translate native transport failures into the shared MCP tool surface."""

from fastmcp.exceptions import ToolError
from fastmcp.tools import ToolResult

from .upstream import ConstructError


async def invoke(operation, **args) -> ToolResult:
    try:
        result = await operation(**args)
    except (ConstructError, OSError) as error:
        raise ToolError(str(error)) from error
    return ToolResult(structured_content=result)
